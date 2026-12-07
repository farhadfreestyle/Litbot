from dotenv import load_dotenv
from openai import OpenAI
import json
import os

load_dotenv()
client = OpenAI(base_url="https://elm.edina.ac.uk/api/v1",)

FETCHED_FILE = "todays_fetched_papers.txt"
TODAYS_PAPERS = "todays_papers.json"

# Papers scoring below this are moved to "Filtered out" on the dashboard.
# Decided here in code, not by the model, so the threshold is always applied.
SCORE_THRESHOLD = 5

VALID_ARCS = {"Arc 1", "Arc 2"}

text_file = open(FETCHED_FILE, "r", encoding="utf-8").read()

prompt = f"""
You are screening papers for a PhD researcher whose thesis is quantitative and computational modelling of human executive function (EF): working memory, cognitive control, inhibition, task switching, planning and attention. His work fits formal models to EF task data (for example evidence accumulation models such as the drift diffusion model and the linear ballistic accumulator, joint and hierarchical Bayesian models, latent variable and psychometric models of EF structure) and uses model parameters as markers for cognitive assessment.

He is NOT interested in neuroscience for its own sake. Imaging, electrophysiology, clinical, pharmacological, intervention or animal studies are only useful to him when they fit or test a quantitative model of behaviour, or produce data or methods he could directly model.

Classify every paper into exactly one arc:

Arc 1, EF modelling: the core contribution is a formal, quantitative model of human EF behaviour or cognition. Includes evidence accumulation models, reinforcement learning models, Bayesian observer or resource rational models, active inference, POMDP or MDP models of planning, hierarchical or joint models of several EF tasks, model based psychometrics, latent variable or factor models of EF, parameter estimation, model comparison and model identifiability work on EF tasks. Modelling papers from computer science or ML count when the object modelled is human cognition.

Arc 2, model ready EF data and assessment: work that does not build a cognitive model itself but is directly usable for modelling EF. Includes reliability and psychometrics of EF tasks, large multi task EF batteries or open datasets, computational phenotyping, model derived digital markers, and neural or eye tracking studies that relate model parameters or trial level EF behaviour to brain or gaze data.

None: everything else, including neural correlates of EF without a behavioural model, clinical or treatment outcome studies, animal or molecular studies, interventions (exercise, meditation, drugs, stimulation), general cognitive decline epidemiology, reviews without a modelling angle, and anything about AI systems.

Hard exclusions, always score 0 and arc None:
Evaluating or benchmarking cognitive abilities of AI models, LLMs or generative systems.
Image or video generation, or reasoning inside generative models.
KV cache, context windows, or "memory" or "attention" meaning a machine learning system's internal state.

Scoring, 0 to 10:
9 to 10: Arc 1 paper whose model directly applies to standard EF tasks or EF structure (for example a new accumulator or joint model of inhibition or switching tasks).
7 to 8: Arc 1 paper on a related cognitive process or a less central EF task, or a strong Arc 2 paper (large EF battery, task reliability for modelling, model parameters linked to neural or gaze data).
5 to 6: Arc 2 paper with useful but partial relevance, or a modelling paper whose link to EF is indirect.
3 to 4: EF behaviour or EF neural correlates with no model and no model ready contribution.
1 to 2: cognition or clinical cognitive outcomes with only a passing link to EF.
0: hard exclusions and unrelated papers.

Calibration rules:
A neural, clinical or animal study without a quantitative behavioural model scores at most 4, even if it is directly about EF.
"Computational analysis" of imaging data (decoding, connectivity, network analysis) is not cognitive modelling.
Judge from the abstract. If the abstract is missing, judge from the title and score conservatively.
Most papers on a normal day should score below 5. Do not inflate scores.

If the input is empty, return {{"papers": []}}.

Return valid JSON only, no preamble, no markdown fences, in exactly this structure:

{{
  "papers": [
    {{
      "title": "exact title from the input",
      "link": "exact link from the input",
      "relevance_score": 0,
      "matched_arc": "Arc 1" or "Arc 2" or "None",
      "reason": "one sentence, specific, saying what model or modelling relevance the paper has, or what it lacks",
      "date_fetched": "the DateAdded value from the input"
    }}
  ]
}}

Papers to evaluate:

{text_file}
"""


def clean_paper(paper):
    """Make every paper match what the dashboard expects, whatever the model returned."""
    try:
        score = int(round(float(paper.get("relevance_score", 0))))
    except (TypeError, ValueError):
        score = 0
    score = max(0, min(10, score))

    arc = str(paper.get("matched_arc") or paper.get("matched_area") or "None").strip()
    arc = " ".join(arc.lower().replace("area", "arc").split()).title()
    if arc not in VALID_ARCS:
        arc = "None"

    return {
        "title": paper.get("title", "").strip(),
        "link": paper.get("link", "").strip(),
        "relevance_score": score,
        "matched_arc": arc,
        "filtered": score < SCORE_THRESHOLD or arc == "None",
        "reason": paper.get("reason", "").strip(),
        "date_fetched": paper.get("date_fetched", ""),
    }


if text_file.strip():
    response = client.responses.create(
        model="gpt-5.5",
        input=prompt,
    )
    new_data = json.loads(response.output_text)
else:
    new_data = {"papers": []}

new_papers = [clean_paper(p) for p in new_data.get("papers", []) if p.get("title")]

if not os.path.exists(TODAYS_PAPERS) or os.path.getsize(TODAYS_PAPERS) == 0:
    data = {"papers": []}
else:
    with open(TODAYS_PAPERS, "r") as file:
        data = json.load(file)

data["papers"].extend(new_papers)

with open(TODAYS_PAPERS, "w") as file:
    json.dump(data, file, indent=4)

kept = sum(not p["filtered"] for p in new_papers)
print(f"Scored {len(new_papers)} papers, {kept} passed the filter.")
