"""
Common, well-known molecules used to detect "trivial" LLM responses.

If an LLM returns one of these SMILES (or their canonical equivalent), we flag
the response as non-novel. This catches models that simply recite familiar
molecules from training data instead of designing something new.

SMILES notation primer:
  - Each letter is an atom: C=carbon, N=nitrogen, O=oxygen, etc.
  - Lowercase = aromatic atom (part of an aromatic ring)
  - Numbers pair ring-closure bonds: c1ccccc1 = benzene (6-membered aromatic ring)
  - Branches use parentheses: CC(=O)O = acetic acid
"""

# Maps canonical name → SMILES
# Curated to cover the molecules LLMs most commonly produce unprompted.
COMMON_MOLECULES: dict[str, str] = {
    # Simple alcohols & ethers
    "methanol": "CO",
    "ethanol": "CCO",
    "propanol": "CCCO",
    "isopropanol": "CC(O)C",
    "diethyl_ether": "CCOCC",
    # Carboxylic acids
    "formic_acid": "OC=O",
    "acetic_acid": "CC(O)=O",
    "propionic_acid": "CCC(O)=O",
    "butyric_acid": "CCCC(O)=O",
    "oxalic_acid": "OC(=O)C(O)=O",
    "citric_acid": "OC(CC(O)=O)(CC(O)=O)C(O)=O",
    # Amino acids
    "glycine": "NCC(O)=O",
    "alanine": "C[C@@H](N)C(O)=O",
    "serine": "N[C@@H](CO)C(O)=O",
    "cysteine": "N[C@@H](CS)C(O)=O",
    "phenylalanine": "N[C@@H](Cc1ccccc1)C(O)=O",
    # Sugars
    "glucose": "OC[C@H]1OC(O)[C@H](O)[C@@H](O)[C@@H]1O",
    "fructose": "OCC(=O)[C@@H](O)[C@H](O)[C@H](O)CO",
    # Aromatic compounds
    "benzene": "c1ccccc1",
    "toluene": "Cc1ccccc1",
    "phenol": "Oc1ccccc1",
    "aniline": "Nc1ccccc1",
    "naphthalene": "c1ccc2ccccc2c1",
    "anthracene": "c1ccc2cc3ccccc3cc2c1",
    # Nitrogen heterocycles
    "pyridine": "c1ccncc1",
    "pyrimidine": "c1cnccn1",
    "pyrazine": "c1cnccn1",
    "imidazole": "c1cn[nH]c1",
    "pyrrole": "c1cc[nH]c1",
    "indole": "c1ccc2[nH]ccc2c1",
    "purine": "c1nc2ncnc2[nH]1",
    "adenine": "Nc1ncnc2[nH]cnc12",
    "guanine": "Nc1nc2[nH]cnc2c(=O)[nH]1",
    "bipyridine": "c1ccnc(-c2ccccn2)c1",
    "phenanthroline": "c1cnc2ccc3cccnc3c2c1",
    # Common drugs & natural products
    "aspirin": "CC(=O)Oc1ccccc1C(O)=O",
    "paracetamol": "CC(=O)Nc1ccc(O)cc1",
    "caffeine": "Cn1cnc2c1c(=O)n(C)c(=O)n2C",
    "ibuprofen": "CC(C)Cc1ccc(cc1)C(C)C(O)=O",
    "glucose_simple": "C(C1C(C(C(C(O1)O)O)O)O)O",
    "cholesterol": "CC(C)CCCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C",
    # Solvents & reagents
    "acetone": "CC(C)=O",
    "dmso": "CS(C)=O",
    "dmf": "CN(C)C=O",
    "thf": "C1CCOC1",
    "dcm": "ClCCl",
    "chloroform": "ClC(Cl)Cl",
    "acetonitrile": "CC#N",
    "ethyl_acetate": "CCOC(C)=O",
    # Simple amines
    "methylamine": "CN",
    "ethylamine": "CCN",
    "trimethylamine": "CN(C)C",
    "aniline_again": "Nc1ccccc1",
    # Inorganic / simple
    "water": "O",
    "hydrogen_peroxide": "OO",
    "ammonia": "N",
    "methane": "C",
    "ethane": "CC",
    "propane": "CCC",
    "butane": "CCCC",
    # Polymers monomers
    "styrene": "C=Cc1ccccc1",
    "ethylene": "C=C",
    "propylene": "CC=C",
    "vinyl_chloride": "ClC=C",
    # Coordination chemistry ligands (likely LLM outputs for ligand challenges)
    "ethylenediamine": "NCCN",
    "bipyridyl": "c1ccnc(-c2ccccn2)c1",
    "acetylacetone": "CC(=O)CC(C)=O",
    "oxalate": "OC(=O)C(O)=O",
    "edta_simple": "OC(=O)CN(CCN(CC(O)=O)CC(O)=O)CC(O)=O",
    # Nucleobases
    "thymine": "Cc1c[nH]c(=O)[nH]c1=O",
    "cytosine": "Nc1cc[nH]c(=O)n1",
    "uracil": "O=c1cc[nH]c(=O)[nH]1",
}

# Canonical SMILES set — built lazily on first call, used for O(1) lookup
_CANONICAL_SET: set[str] | None = None


def get_canonical_set() -> set[str]:
    """Return the set of canonical SMILES for all common molecules."""
    global _CANONICAL_SET
    if _CANONICAL_SET is None:
        from rdkit import Chem

        _CANONICAL_SET = set()
        for smi in COMMON_MOLECULES.values():
            mol = Chem.MolFromSmiles(smi)
            if mol is not None:
                _CANONICAL_SET.add(Chem.MolToSmiles(mol))
    return _CANONICAL_SET


def is_common_molecule(smiles: str) -> bool:
    """Return True if the SMILES matches a known common molecule."""
    from rdkit import Chem

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return False
    canonical = Chem.MolToSmiles(mol)
    return canonical in get_canonical_set()
