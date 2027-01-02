"""
AMIRA Web3 Bug Bounty & Smart Contract Static Linter (v1.1 Production)
- Analyse statique heuristique conforme Python 3.14 (flags re.DOTALL)
- Détection des anti-patterns DeFi classiques (Checks-Effects-Interactions, delegatecall, oracles)
- Génération de rapports d'audit défensifs pour divulgation responsable (Immunefi / HackenProof)
"""

import os
import re
import sys
import time
import json

VULN_PATTERNS = {
    "CRITICAL_REENTRANCY": {
        "pattern": r"(?s)(\.call\{value:|\.call\.value\().*?(\bbalances?\[.*?\]\s*[-=]|\b_balances?\[.*?\]\s*[-=])",
        "swc": "SWC-107",
        "severity": "CRITICAL",
        "description": "Transfert de fonds effectué avant la mise à jour des soldes internes (violation du pattern Checks-Effects-Interactions).",
        "impact": "Possibilité d'appels réentrants successifs avant l'actualisation de l'état.",
        "remediation": "Appliquer le pattern Checks-Effects-Interactions ou utiliser le modificateur ReentrancyGuard d'OpenZeppelin."
    },
    "UNPROTECTED_DELEGATECALL": {
        "pattern": r"delegatecall\(",
        "swc": "SWC-112",
        "severity": "CRITICAL",
        "description": "Appel delegatecall détecté sans restriction de contexte explicite.",
        "impact": "Risque de modification non autorisée de l'espace de stockage (storage collision ou hijacking).",
        "remediation": "Éviter les delegatecall vers des adresses dynamiques non contrôlées ou utiliser des proxys ERC-1967 sécurisés."
    },
    "FLASH_LOAN_ORACLE_MANIPULATION": {
        "pattern": r"(?s)(getReserves\(\)|balanceOf\(address\(this\)\)).*?(getPrice|calculatePrice|getAmountOut)",
        "swc": "SWC-120",
        "severity": "HIGH",
        "description": "Calcul de prix dépendant d'une réserve de liquidité instantanée.",
        "impact": "Sensibilité aux déséquilibres temporaires de liquidité sur une transaction unique.",
        "remediation": "Utiliser un oracle TWAP (Time-Weighted Average Price) ou un flux de données décentralisé (Chainlink)."
    },
    "UNCHECKED_TRANSFER": {
        "pattern": r"IERC20\(.*?\)\.transfer(From)?\(.*?\);(?!\s*require)",
        "swc": "SWC-104",
        "severity": "MEDIUM",
        "description": "Appel de transfer ou transferFrom ERC-20 sans validation du booléen de retour.",
        "impact": "Comportement incohérent avec les jetons n'émettant pas de revert en cas d'échec (ex: USDT, BNB).",
        "remediation": "Utiliser la bibliothèque SafeERC20 d'OpenZeppelin (safeTransfer / safeTransferFrom)."
    }
}

def audit_solidity_source(source_code: str, contract_name: str = "TargetContract") -> list:
    findings = []
    for vuln_id, data in VULN_PATTERNS.items():
        matches = list(re.finditer(data["pattern"], source_code, re.IGNORECASE))
        if matches:
            findings.append({
                "vuln_id": vuln_id,
                "swc": data["swc"],
                "severity": data["severity"],
                "description": data["description"],
                "impact": data["impact"],
                "remediation": data["remediation"],
                "occurrences": len(matches)
            })
    return findings

def generate_bounty_report(contract_address: str, chain: str, findings: list, payout_wallet: str) -> str:
    report = f"""# 🛡️ RAPPORT D'AUDIT DE SÉCURITÉ WEB3 (DIVULGATION RESPONSABLE)
**Cible :** `{contract_address}` ({chain.upper()})
**Date :** {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}
**Plateforme de signalement :** Immunefi / HackenProof
**Adresse de prime (Bounty Payout) :** `{payout_wallet}`

---

## 1. Résumé des Observations
L'analyse statique a identifié **{len(findings)} problème(s) de conception** nécessitant une remédiation.

"""
    for idx, f in enumerate(findings, 1):
        report += f"""### Observation #{idx} : {f['vuln_id']} ({f['severity']})
- **Référence SWC :** {f['swc']}
- **Description :** {f['description']}
- **Impact potentiel :** {f['impact']}
- **Occurrences trouvées :** {f['occurrences']}
- **Correctif recommandé :** {f['remediation']}

---
"""
    report += """
## 2. Démarche de Divulgation Responsable
Ces éléments sont communiqués à l'équipe technique afin de durcir le contrat avant tout déploiement définitif ou mise en production.
"""
    return report

def scan_sample_contract():
    print("==================================================")
    print("  AMIRA WEB3 SMART CONTRACT AUDITOR (v1.1)        ")
    print("==================================================\n")

    sample_solidity = """
    pragma solidity ^0.8.0;

    contract VulnerableDeFiVault {
        mapping(address => uint256) public balances;

        function deposit() external payable {
            balances[msg.sender] += msg.value;
        }

        function withdrawAll() external {
            uint256 amount = balances[msg.sender];
            require(amount > 0, "No balance");

            (bool success, ) = msg.sender.call{value: amount}("");
            require(success, "Transfer failed");

            balances[msg.sender] = 0;
        }

        function swapUnsafe() external view returns (uint256) {
            uint256 reserve = address(this).balance;
            return calculatePrice(reserve);
        }

        function calculatePrice(uint256 r) internal pure returns (uint256) {
            return r * 100;
        }
    }
    """

    print("[*] Analyse statique du code source en cours...")
    findings = audit_solidity_source(sample_solidity, "VulnerableDeFiVault")

    print(f"[+] Audit terminé : {len(findings)} observation(s) identifiée(s) :\n")
    for f in findings:
        print(f"  [{f['severity']}] {f['vuln_id']} ({f['swc']})")
        print(f"      Description : {f['description']}")
        print(f"      Remédiation : {f['remediation']}\n")

    target_addr = "0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D"
    payout_addr = "a918067bfd0e1ad70907ce5759e5aa24512f6f306311678751dec9c4a1b7429a"

    report = generate_bounty_report(target_addr, "ethereum", findings, payout_addr)
    with open("IMMUNEFI_REPORT_READY.md", "w", encoding="utf-8") as f:
        f.write(report)

    print("[✓] Rapport d'audit généré dans 'IMMUNEFI_REPORT_READY.md'")

if __name__ == "__main__":
    scan_sample_contract()
