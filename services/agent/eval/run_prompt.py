"""Try one version of the role-suggestion prompt on the Langfuse dataset "roles-suggest", before staff get it.

    docker compose exec agent python eval/run_prompt.py 2        # the version to try

It runs the app's own code (names replaced, answer parsed) with the version you ask for, whatever its label. An item is
    input:           {"description": "...", "students": {"<full name>": "male" | "female", ...}}
    expected output: {"<full name>": "initiator" | "target" | "witness" | "involved", ...}
Every item runs REPEAT times: the model can be right once and wrong the next time. The answers and the score
roles_correct are saved in Langfuse, under the dataset's experiments. Made-up cases only.
"""
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langfuse import Evaluation, get_client, propagate_attributes  # noqa: E402

import prompts  # noqa: E402
import roles_suggest  # noqa: E402
import tracing  # noqa: E402
from config import settings  # noqa: E402
from llm import make_llm  # noqa: E402

REPEAT = 5
NAME = "roles-suggest"


def roles_correct(*, output, expected_output, **_):
    return Evaluation(name="roles_correct", value=int(output == expected_output), data_type="BOOLEAN")


def main(version: int) -> None:
    langfuse, s = get_client(), settings()
    prompt = langfuse.get_prompt(NAME, version=version)
    prompts.get = lambda name: (prompt.prompt, propagate_attributes(prompt=prompt))   # instead of "production"
    llm = make_llm(s.suggest_model, s.aws_region, max_tokens=300, read_timeout=10, attempts=1)   # as in main.py

    def task(*, item, **_):
        students = [{"id": i, "name": n, "gender": g} for i, (n, g) in enumerate(item.input["students"].items())]
        # _suggest, not suggest: a failed call must show as an error here, not count as a wrong answer.
        roles = roles_suggest._suggest(llm, item.input["description"], students, [], tracing.callbacks(), [])
        return {x["name"]: roles.get(x["id"]) for x in students}

    dataset = langfuse.get_dataset(NAME)
    right, answered, wrong = Counter(), Counter(), defaultdict(Counter)
    for _ in range(REPEAT):
        result = dataset.run_experiment(name=f"prompt-v{version}", task=task, evaluators=[roles_correct], max_concurrency=4)
        for r in result.item_results:
            answered[r.item.id] += 1
            if r.evaluations and r.evaluations[0].value:
                right[r.item.id] += 1
            else:
                wrong[r.item.id][", ".join(f"{n}: {role}" for n, role in r.output.items())] += 1
    langfuse.flush()

    for item in dataset.items:
        print(f"{right[item.id]}/{answered[item.id]}  {item.input['description']}")
        for answer, times in wrong[item.id].most_common():
            print(f"       {times}x  {answer}")
    print(f"\nprompt v{version}: {right.total()}/{answered.total()} correct")
    if answered.total() < REPEAT * len(dataset.items):
        print("Some calls failed and were not counted; see the errors above.")


if __name__ == "__main__":
    main(int(sys.argv[1]))
