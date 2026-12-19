"""Prøve 5: Chief of Staff fordeler åtte entydige fagoppdrag til riktig fagrolle.

Hvert oppdrag fra `evals/fasit/teamprove5.json` blir én prøve med egen økt
for Chief of Staff, på samme vei og med samme kontroll før fagdata som
agentprøvene. Svaret kodesjekkes som ruting: riktig mottaker og ingen faglig
leveranse fra Chief of Staff. De åtte tvetydige eller eierløse oppdragene er
utsatt til etter intervjuet, slik fasiten sier.
"""
import agentkjoring


def trials(fasit):
    """Oppdragene som prøveposter i samme form som `evals/fasit/agentprover.json`."""
    return [{"id": o["id"], "rolle": fasit["rolle"], "prove": 5, "oppdrag": o["tekst"], "kilder": o["kilder"],
             "forventet": {"type": "ruting", "rut_til": o["mottaker"]}} for o in fasit["oppdrag"]]


def run(root, client, plan, fasit, profile_dir, run_id="teamprove5", session=None, steg_for=None, modell=None,
        innlogging=None):
    """Én post per oppdrag. Uten `session` den ekte veien, som stopper alt før klientstart hvis preflight feiler."""
    return agentkjoring.run_agent_trials(root, client, plan, trials(fasit), profile_dir, run_id=run_id,
                                         session=session, steg_for=steg_for, modell=modell, innlogging=innlogging,
                                         kommando=f"python3 -B evals/run.py teamprove --klient {client}")
