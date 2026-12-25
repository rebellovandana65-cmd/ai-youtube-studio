"""Editorial helpers: hook alternatives, explainability and story-level quality gates."""
import re

def hook_candidates(region,stories):
    title=stories[0]["title"]
    return [f"Here is what matters in {region.title()} news today.",
            f"First, the headline: {title}.",
            f"Your {region.title()} news briefing starts here."]

def choose_hook(region,stories):
    # A transparent readability heuristic; not a claim to predict virality.
    options=hook_candidates(region,stories)
    return max(options,key=lambda x:(len(x.split())<=12, bool(re.search(r"\d",x)), -abs(len(x)-65)))

def story_checks(stories):
    issues=[]
    for i,s in enumerate(stories):
        if not s.get("url","").startswith("https://"): issues.append(f"story {i+1}: missing HTTPS source")
        if len(s.get("title","").split())<4: issues.append(f"story {i+1}: headline too short")
        if not s.get("description"): issues.append(f"story {i+1}: no feed summary; narration must disclose this")
        if s.get("corroboration_count",1)<2: issues.append(f"story {i+1}: single-source report")
    return issues
