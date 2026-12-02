import sys
from openai import OpenAI
client = OpenAI()
def ask(question: str, model: str="gpt-4o-mini", temp: float=0.7) -> str:
    """Single LLM call returns the assistance reply"""
    resp=client.chat.completions.create(
        model=model, 
        temperature=temp, 
        messages=[
            {"role":"system","content":"You are concise."},
            {"role":"user","content":question}
           ],
    )
    return resp.choices[0].message.content

if __name__ ==  "__main__":
    if len(sys.argv) < 2:
        print("Please provide a question")
        sys.exit(1)
    question=sys.argv[1]
    answer = ask(question)
    print(answer)
