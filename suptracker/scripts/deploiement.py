"""What suptracker-deploiement.yml deploys, and whether it must (sprint A5.2 step 2, owner 2026-12-08).

Vercel's git deployments are off (vercel.json `git.deploymentEnabled`): the deploy workflow runs on a push to main,
after a workflow that committed data on main (workflow_run), and by hand (a work branch: only by hand since 2026-12-27). Two questions, answered here so a red team can
replay them (scripts/redteam_entrepot.py):

    python scripts/deploiement.py cible --event push --ref main [--branche-run B] [--production true]
        -> « branche=<name> », « production=true|false », « force=true|false » lines for $GITHUB_OUTPUT; exit 1 on a branch
           that is never deployed or a production asked from another branch than main
    python scripts/deploiement.py precedent --branche main --cible production
        -> the commit of the newest READY deployment of that branch and target, read from Vercel's API (the `commit` and
           `branche` metadata the workflow writes on every deployment), or nothing when none is found or the API fails

    python scripts/deploiement.py promouvoir --url https://….vercel.app --sha <commit>
        -> gives the site's address to that checked version (POST /v10/projects/…/promote/…, the call `vercel promote` makes). The
           command itself also asks who the user is, which a key limited to the project cannot answer (« User not found », first
           run, 2026-12-25). Refuses a version that is not this commit's production one; exit 1 = not put online (the sentence printed says why)

The workflow then runs vercel_ignore.sh with that commit as VERCEL_GIT_PREVIOUS_SHA: the SAME rule as the git deployments
had (a production deploys when a deployed file changed, the pointer data/entrepot.json included; a preview only for code).
Any doubt deploys: no previous deployment, an API error, a commit missing from the clone.

Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.vercel.com/v6/deployments"
HOTE = "https://api.vercel.com"
URL_RE = re.compile(r"^https://([a-z0-9-]+\.vercel\.app)$")
BRANCHE_RE = re.compile(r"^(main|claude/[A-Za-z0-9._-]+)$")     # the only branches ever deployed
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
EVENTS = {"push", "workflow_run", "workflow_dispatch"}
LIMITE = 40                  # deployments read back: a branch's previous one is among the newest of its target


def cible(event: str, ref: str, branche_run: str = "", production: str = "") -> dict:
    """The branch to deploy and whether it goes to production. A push or a data run deploys main to production and a claude/
    branch as a preview; by hand, production only when asked AND from main. Raises ValueError on anything else."""
    if event not in EVENTS:
        raise ValueError(f"événement non déployé : {event}")
    branche = branche_run if event == "workflow_run" else ref
    if not BRANCHE_RE.fullmatch(branche or ""):
        raise ValueError(f"branche jamais déployée : {branche!r}")
    if event == "workflow_dispatch":
        prod = production == "true"
        if prod and branche != "main":
            raise ValueError("la production se déploie depuis main seulement")
    else:
        prod = branche == "main"
    return {"branche": branche, "production": "true" if prod else "false", "force": "true" if event == "workflow_dispatch" else "false"}


def precedent(deployments: list, branche: str, target: str) -> str:
    """The commit of the newest READY deployment of `branche` for `target` ("production" or "preview"), or "".
    Only the metadata this workflow writes count (a git deployment of the past carries none: it is not « ours »). Audit 10 PR 14: a
    production version that failed its check stays STAGED (Vercel's `readySubstate`: production does not serve it): never « previous »,
    else the next run would find nothing to deploy and the site would keep the older one."""
    best = None
    for d in deployments if isinstance(deployments, list) else []:
        if not isinstance(d, dict):
            continue
        state = d.get("readyState") or d.get("state")
        tgt = d.get("target") or "preview"
        meta = d.get("meta") if isinstance(d.get("meta"), dict) else {}
        commit, br = meta.get("commit"), meta.get("branche")
        if target == "production" and d.get("readySubstate") == "STAGED":
            continue
        if state != "READY" or tgt != target or br != branche or not isinstance(commit, str) or not SHA_RE.fullmatch(commit):
            continue
        created = d.get("created") or d.get("createdAt") or 0
        if not isinstance(created, (int, float)):
            continue
        if best is None or created > best[0]:
            best = (created, commit)
    return best[1] if best else ""


def lire_api(target: str, token: str, project: str, team: str, timeout: float = 20.0) -> list:
    q = {"projectId": project, "teamId": team, "limit": str(LIMITE), "state": "READY", "target": target}
    req = urllib.request.Request(f"{API}?{urllib.parse.urlencode(q)}", headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8")).get("deployments") or []


def appel(method: str, chemin: str, token: str, team: str, timeout: float = 30.0) -> tuple[int, dict]:
    """(HTTP status, JSON body) of one call to Vercel's API; an error answer is returned, never raised."""
    req = urllib.request.Request(f"{HOTE}{chemin}{'&' if '?' in chemin else '?'}{urllib.parse.urlencode({'teamId': team})}", method=method,
                                 data=b"{}" if method == "POST" else None,
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            code, brut = r.status, r.read()
    except urllib.error.HTTPError as e:
        code, brut = e.code, e.read()
    try:
        corps = json.loads(brut.decode("utf-8") or "{}")
    except ValueError:
        corps = {}
    return code, corps if isinstance(corps, dict) else {}


def promouvoir(url: str, sha: str, project: str, demander, attendre=time.sleep, essais: int = 24) -> tuple[bool, str]:
    """(online?, sentence). `demander(method, path)` calls Vercel. The version is read back first: it must be this commit's, ready, and
    built for production (Vercel would rebuild another one). Then the address is moved, and the move is followed to its end."""
    m = URL_RE.fullmatch(url or "")
    if not m or not SHA_RE.fullmatch(sha or ""):
        return False, "adresse ou commit inattendu"
    code, d = demander("GET", f"/v13/deployments/{m.group(1)}")
    ident, meta = d.get("id"), d.get("meta") if isinstance(d.get("meta"), dict) else {}
    if code != 200 or not re.fullmatch(r"dpl_[A-Za-z0-9]+", ident if isinstance(ident, str) else ""):
        return False, f"version illisible chez Vercel (HTTP {code})"
    if meta.get("commit") != sha or d.get("target") != "production" or d.get("readyState") != "READY":
        return False, "cette version n'est pas celle de ce commit, prête et construite pour la production"
    suite = "le contrôle du site qui suit décide"
    try:
        code, r = demander("POST", f"/v10/projects/{project}/promote/{ident}")
    except OSError as e:                       # the request may have arrived: only the live site can tell
        return True, f"demande envoyée, réponse perdue ({type(e).__name__}) : {suite}"
    if not 200 <= code < 300:
        err = r.get("error") if isinstance(r.get("error"), dict) else {}
        return False, f"Vercel refuse la mise en ligne (HTTP {code}, {str(err.get('code') or 'sans code')[:60]})"
    if code == 202:
        return False, "Vercel a mis la demande en attente d'une autre mise en ligne"
    for _ in range(essais):
        try:                                   # rollbackInfo: without it Vercel leaves `lastAliasRequest` empty
            code, p = demander("GET", f"/v9/projects/{project}?rollbackInfo=true")
        except OSError:                        # a passing network trouble: asked again
            code, p = 0, {}
        etat = p.get("lastAliasRequest") if isinstance(p.get("lastAliasRequest"), dict) else {}
        if code == 200 and etat.get("toDeploymentId") == ident:
            if etat.get("jobStatus") == "succeeded":
                return True, f"version {sha[:7]} mise en ligne"
            if etat.get("jobStatus") == "skipped":           # Vercel: the address already serves it
                return True, f"rien à déplacer selon Vercel : {suite}"
            if etat.get("jobStatus") == "failed":
                return False, "la mise en ligne a échoué chez Vercel : vérifiez quelle version le site sert (/api/version)"
        attendre(5)
    return True, "demande acceptée par Vercel, sans confirmation lue : " + suite


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("cible")
    c.add_argument("--event", required=True)
    c.add_argument("--ref", default="")
    c.add_argument("--branche-run", default="")
    c.add_argument("--production", default="")
    p = sub.add_parser("precedent")
    p.add_argument("--branche", required=True)
    p.add_argument("--cible", choices=("production", "preview"), required=True)
    m = sub.add_parser("promouvoir")
    m.add_argument("--url", required=True)
    m.add_argument("--sha", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "cible":
        try:
            out = cible(a.event, a.ref, a.branche_run, a.production)
        except ValueError as e:
            print(f"::error::{e}", file=sys.stderr)
            return 1
        for k, v in out.items():
            print(f"{k}={v}")
        return 0
    token, project, team = (os.environ.get(k, "") for k in ("VERCEL_TOKEN", "VERCEL_PROJECT_ID", "VERCEL_ORG_ID"))
    if a.cmd == "promouvoir":
        try:
            ok, dit = promouvoir(a.url, a.sha, project, lambda methode, chemin: appel(methode, chemin, token, team)) if token and project and team \
                else (False, "jeton ou identifiant Vercel absent")
        except (urllib.error.URLError, OSError) as e:
            ok, dit = False, f"Vercel ne répond pas ({type(e).__name__})"
        print(dit if ok else f"::error::{dit}")
        return 0 if ok else 1
    if not (token and project and team):
        print("deploiement: pas de jeton ou d'identifiant Vercel : déploiement (dans le doute, on déploie)", file=sys.stderr)
        return 0
    try:
        deps = lire_api(a.cible, token, project, team)
    except (urllib.error.URLError, OSError, ValueError) as e:
        print(f"deploiement: API Vercel illisible ({type(e).__name__}) : déploiement (dans le doute, on déploie)", file=sys.stderr)
        return 0
    commit = precedent(deps, a.branche, a.cible)
    if commit:
        print(commit)
    return 0


if __name__ == "__main__":
    sys.exit(main())
