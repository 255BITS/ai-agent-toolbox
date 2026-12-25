from anthropic import Anthropic, AsyncAnthropic
from openai import OpenAI
import os

def anthropic_llm_call(prompt: str, system_prompt: str = "", model="claude-sonnet-5-6") -> str:
    """
    Calls the model with the given prompt and returns the response.

    Args:
        prompt (str): The user prompt to send to the model.
        system_prompt (str, optional): The system prompt to send to the model. Defaults to "".
        model (str, optional): The model to use for the call. Defaults to "claude-sonnet-5-6".

    Returns:
        str: The response from the language model.
    """
    client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    messages = [{"role": "user", "content": prompt}]
    response = client.messages.create(
        model=model,
        max_tokens=16000,
        system=system_prompt,
        messages=messages,
    )
    return "".join(block.text for block in response.content if block.type == "text")

def r1_llm_call(prompt: str, system_prompt: str = "", model: str = "deepseek-reasoner", base_url: str = "https://api.deepseek.com") -> str:
    """
    Calls the model with the given prompt and returns the response.

    Args:
        prompt (str): The user prompt to send to the model.
        system_prompt (str, optional): The system prompt to send to the model. Defaults to "".
        model (str, optional): The model to use for the call.
        base_url (str, optional): The base URL of the API. Defaults to "https://api.deepseek.com".

    Returns:
        str: The response from the language model.
    """
    client = OpenAI(api_key=os.environ["DEEPSEEK_API_KEY"], base_url=base_url)

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    response = client.chat.completions.create(
        model=model,
        messages=messages
    )

    return "<think>"+response.choices[0].message.reasoning_content+"</think>"+response.choices[0].message.content

async def anthropic_stream(system_prompt: str, prompt: str, model="claude-sonnet-5-6"):
    """Async generator that yields chunks from Anthropic's streaming API"""
    client = AsyncAnthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    
    async with client.messages.stream(
        model=model,
        max_tokens=16000,
        system=system_prompt,
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        async for event in stream:
            if event.type == "content_block_delta" and event.delta.type == "text_delta":
                yield event.delta.text
