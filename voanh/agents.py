"""Equipe agentique parallele : manager + N workers sur le pool de cles."""
import asyncio, json
import agnes_client

MANAGER_PROMPT = """Tu es un manager d'equipe d'agents. Decoupe la tache de l'utilisateur
en exactement {n} sous-taches INDEPENDANTES, courtes et precis.
Repond UNIQUEMENT en JSON: {{"subtasks": ["...", "..."]}}"""

WORKER_PROMPT = """Tu es un agent travailleur expert. Execute cette sous-tache de facon
concise et concrete (code inclus si pertinent). Sous-tache: {sub}"""

SYNTH_PROMPT = """Tu es le manager. Fusionne les resultats de tes agents en une reponse
finale claire et coherente pour l'utilisateur.

Tache originale: {task}

Resultats des agents:
{results}"""

async def _llm(prompt: str) -> str:
    return await agnes_client.chat(
        [{"role": "system", "content": "Tu es un agent de code utile et concis."},
         {"role": "user", "content": prompt}])

async def run_team(task: str, n_workers: int = 3) -> dict:
    # 1. Le manager decoupe (1 appel sur une cle du pool)
    plan_raw = await _llm(MANAGER_PROMPT.format(n=n_workers) + "\nTache: " + task)
    try:
        subtasks = json.loads(plan_raw[plan_raw.find('{'):plan_raw.rfind('}')+1])["subtasks"][:n_workers]
    except Exception:
        subtasks = [task]

    # 2. Les workers tournent EN PARALLELE, chacun reserve sa propre cle via pool.acquire()
    async def worker(i, sub):
        try:
            res = await _llm(WORKER_PROMPT.format(sub=sub))
            return "### Agent " + str(i + 1) + " : " + sub + "\n" + res
        except RuntimeError as e:
            return "### Agent " + str(i + 1) + " : " + sub + "\n(Echec: " + str(e) + ")"
    results = await asyncio.gather(*[worker(i, s) for i, s in enumerate(subtasks)])

    # 3. Synthese finale
    final = await _llm(SYNTH_PROMPT.format(task=task, results="\n\n".join(results)))
    return {"subtasks": subtasks, "results": results, "final": final}
