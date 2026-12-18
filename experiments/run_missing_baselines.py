from src.baselines import evaluate_baselines


jobs = [
    ("compas", "gb", range(1, 6)),       # 5 seeds
    ("adult", "logit", range(1, 11)),    # 10 seeds
    ("adult", "gb", range(1, 4)),        # 3 seeds
]

for dataset, classifier, seeds in jobs:
    for seed in seeds:
        df = evaluate_baselines(
            dataset,
            classifier,
            seed=seed,
            alpha=0.10,
            save_dir="results_splitfix",
        )
        print(f"saved {dataset}/{classifier}, seed={seed}")

