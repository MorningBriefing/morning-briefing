"""Conservative exclusion plus model-based source grounding; never claims perfect classification."""
import re

BANNED = re.compile(
    r"전망|예상|관측|내다봤|내다보|목표\s*주가|투자의견|매수|매도|추천주|수혜주|칼럼|사설|기고|"
    r"\b(forecast\w*|outlook|predict\w*|expect\w*|projected|projection\w*|opinion|editorial|"
    r"recommend\w*|buy|sell|bullish|bearish|price.target|could|may|might|will|would|should)\b|"
    r"prévi\w*|prévoi\w*|perspective\w*|anticip\w*|attend\w*|pourrait|devrait|devraient|"
    r"objectif.de.cours|acheter|vendre|conseil.boursier|tribune", re.I)

def excluded(text):
    return bool(BANNED.search(text))

def numeric_tokens(text):
    return set(re.findall(r"\d+(?:[.,]\d+)*", text))

def valid_summary(result, article, language):
    if not isinstance(result, dict) or result.get("include") is not True:
        return False
    title, summary, evidence = result.get("title_ko"), result.get("summary"), result.get("evidence")
    if not all(isinstance(x, str) and x.strip() for x in (title, summary, evidence)):
        return False
    source = article["title"] + "\n" + article["excerpt"]
    return (result.get("language") == language and result.get("country") == article["country"]
            and len(title) <= 180 and len(summary) <= 750 and bool(re.search("[가-힣]", title))
            and evidence in source and len(evidence) >= 15
            and not excluded(title + " " + summary)
            and numeric_tokens(title + " " + summary) <= numeric_tokens(source))
