"""The workflow that releases security updates by itself: the new package runs only in a job that may not write, and the job that may
write runs nothing of it. (Read as text: what GitHub does with it can only be seen there.)"""
import re
from pathlib import Path
from helper import done, ok

text = (Path(__file__).parents[1] / ".github/workflows/dependabot-security.yml").read_text(encoding="utf-8")
text = re.sub(r"(?m)(^|\s)#.*$", "", text)
head, body = text.split("\njobs:\n")
jobs = dict(zip(*[iter(re.split(r"(?m)^  ([\w-]+):\n", body)[1:])] * 2))
RUNS = r"pip install|\.devenv|playwright|uvicorn|requirements\.txt|setup-python|smoke\.py|update_test\.py"
ok("two jobs, the second only after the first", list(jobs) == ["test", "release"] and "needs: test\n" in jobs["release"], list(jobs))
ok("no rights for all jobs together", re.search(r"(?m)^permissions: \{\}\s*$", head) and "write" not in head, head)
ok("the job that runs the package may only read, and leaves no token behind", re.search(RUNS, jobs["test"]) and "write" not in jobs["test"]
   and re.search(r"permissions:\n +contents: read\n", jobs["test"]) and "persist-credentials: false" in jobs["test"] and "token" not in jobs["test"])
ok("the job that may write runs nothing of it", "contents: write" in jobs["release"] and not re.search(RUNS, jobs["release"]), re.findall(RUNS, jobs["release"]))
ok("merged is what was tested", "--match-head-commit" in jobs["release"] and "pull_request.head.sha" in jobs["test"])
ok("only for Dependabot", "github.actor == 'dependabot[bot]'" in jobs["test"])
# the tag it pushes starts no workflow by itself: every one that builds something for a tag is started by hand, or its users wait in vain
tagged = [w.name for w in sorted((Path(__file__).parents[1] / ".github/workflows").glob("*.yml")) if re.search(r'(?m)^ +tags: \["v\*"\]', w.read_text(encoding="utf-8"))]
ok("every package is built for it, the Docker image too", len(tagged) >= 4 and all(f"gh workflow run {n} " in jobs["release"] for n in tagged), tagged)
done()
