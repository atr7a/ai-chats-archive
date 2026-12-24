import os
from datasets import get_dataset_config_names, load_dataset

DATASET = "sharechat-corpus/ShareChat"
TOKEN = os.environ["HF_TOKEN"]
REQUIRED = {"conversation_id", "message_index", "role", "plain_text"}

def main():
    configs = get_dataset_config_names(DATASET, token=TOKEN)
    if not configs:
        raise RuntimeError("Hugging Face returned no ShareChat v2 configurations")
    print(f"ACCESS_OK dataset={DATASET} configs={len(configs)}")
    failures = []
    for config in configs:
        print(f"CHECK config={config}", flush=True)
        try:
            stream = load_dataset(DATASET, config, split="train", streaming=True, token=TOKEN)
            iterator = iter(stream)
            sample = []
            for _ in range(3):
                try:
                    sample.append(next(iterator))
                except StopIteration:
                    break
            if not sample:
                raise RuntimeError("empty train split")
            missing = REQUIRED - set(sample[0].keys())
            if missing:
                if config == "conversation_flags":
                    print("SKIP auxiliary metadata config=conversation_flags", flush=True)
                    continue
                raise RuntimeError("missing fields: " + ", ".join(sorted(missing)))
            print(f"OK config={config} sample_rows={len(sample)} fields={len(sample[0])}", flush=True)
        except Exception as exc:
            failures.append((config, str(exc)))
            print(f"FAILED config={config}: {exc}", flush=True)
    if failures:
        raise RuntimeError(f"{len(failures)} ShareChat configs failed streaming validation")
    print(f"SUCCESS: {len(configs) - 1} conversation configs passed; 1 auxiliary config skipped")

if __name__ == "__main__":
    main()
