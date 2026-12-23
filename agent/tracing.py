import os
from contextlib import nullcontext

_provider = None

def setup():
    global _provider
    if _provider or not os.getenv("FI_API_KEY"):
        return _provider
    from fi_instrumentation import register
    from fi_instrumentation.fi_types import ProjectType
    from traceai_openai import OpenAIInstrumentor
    _provider = register(project_name="refundguard", project_type=ProjectType.OBSERVE)
    OpenAIInstrumentor().instrument(tracer_provider=_provider)
    return _provider

def span(name):
    if _provider:
        return _provider.get_tracer("refundguard").start_as_current_span(name)
    return nullcontext()
