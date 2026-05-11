"""
RunPod Serverless Handler for Aminu AI
Deploy this as a RunPod serverless endpoint with Qwen2.5-7B-Instruct.

Docker image: build from this file, push to Docker Hub, then
create a RunPod Serverless endpoint pointing to your image.

GPU recommendation: RTX 4090 or A100 (16GB+ VRAM for Qwen2.5-7B)
"""
import runpod
from transformers import AutoTokenizer, AutoModelForCausalLM
import torch

MODEL_ID = "Qwen/Qwen2.5-7B-Instruct"

print(f"Loading model: {MODEL_ID}")

tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=True)
model = AutoModelForCausalLM.from_pretrained(
    MODEL_ID,
    torch_dtype=torch.float16,
    device_map="auto",
    trust_remote_code=True,
)
model.eval()

print("Model loaded and ready!")


def handler(job):
    """
    Expected input format:
    {
      "input": {
        "messages": [
          {"role": "system", "content": "..."},
          {"role": "user",   "content": "Sannu!"}
        ],
        "max_new_tokens": 1024,
        "temperature": 0.7,
        "top_p": 0.9,
        "repetition_penalty": 1.1
      }
    }
    """
    job_input = job.get("input", {})
    messages         = job_input.get("messages", [])
    max_new_tokens   = job_input.get("max_new_tokens", 1024)
    temperature      = job_input.get("temperature", 0.7)
    top_p            = job_input.get("top_p", 0.9)
    rep_penalty      = job_input.get("repetition_penalty", 1.1)

    if not messages:
        return {"error": "No messages provided"}

    # Apply chat template
    text = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
    )
    inputs = tokenizer([text], return_tensors="pt").to(model.device)

    with torch.no_grad():
        output_ids = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            temperature=temperature,
            top_p=top_p,
            repetition_penalty=rep_penalty,
            do_sample=True,
            pad_token_id=tokenizer.eos_token_id,
        )

    # Strip input tokens from output
    generated = output_ids[0][inputs.input_ids.shape[1]:]
    response_text = tokenizer.decode(generated, skip_special_tokens=True)

    return {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": response_text.strip(),
                }
            }
        ]
    }


if __name__ == "__main__":
    runpod.serverless.start({"handler": handler})
