from agents.llm import llm_client


def llm_status(request):
    c = llm_client()
    return {"llm_mock": c.mock, "llm_model": c.model}
