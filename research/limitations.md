# AnastoSense Scientific & Engineering Limitations

1. **Not a Medical Device:** AnastoSense is an educational and research prototype. It is not cleared, approved, or clinically validated for patient care, autonomous diagnosis, or treatment decisions.
2. **Synthetic Data & Fictional Cases Only:** Every patient case (`CASE-A` through `CASE-G`) and every ML training/evaluation record is synthetic. Model evaluation metrics (AUROC, PR-AUC, Brier score) describe synthetic distribution separation only.
3. **Optical RGB Cannot Detect Amylase:** A `TCS34725` broad RGB+clear sensor measures optical transmission/colour only (blue peak ~465 nm), not 405 nm enzymatic `CNPG3` kinetics, and cannot identify α-amylase or convert raw counts to `U/L` without a validated biochemical assay and calibrated 405 nm optical path.
4. **Population Generalisability:** Published drain-fluid amylase evidence is strongest in selected non-diverted rectal/low anterior resection cohorts and cannot be extrapolated universally to colonic anastomoses, diverted patients, or varying drain placements.
5. **Drain Absence:** Many colorectal operations (especially colonic resections under ERAS protocols) are performed without peritoneal drains. Absence of a drain makes local drain biomarkers `Not Applicable` and never implies reassurance.
6. **Missing Data & Uncertainty:** Missing observations, pending imaging, or unavailable laboratory assays are explicitly surfaced as gaps rather than normal/negative values.
7. **Prevention Hub Scope:** Tab 2 presents educational research concepts (preclinical hydrogels, extracellular vesicles, microbiome research, perfusion imaging, reinforcement materials) and must not be interpreted as clinical treatment directives.
