# Agents

Cinq agents pour Claude, chacun dans un fichier `SKILL.md`.

| Agent | Rôle |
|---|---|
| [audit-calculs](audit-calculs/SKILL.md) | Recalcule les chiffres et les compare à des cas de référence |
| [audit-methode](audit-methode/SKILL.md) | Vérifie le choix du modèle, son application et ses hypothèses |
| [audit-code](audit-code/SKILL.md) | Cherche les bugs, les erreurs silencieuses et ce qui empêche de relancer le projet |
| [audit-donnees](audit-donnees/SKILL.md) | Contrôle la qualité des données et la confidentialité |
| [redaction-note-technique](redaction-note-technique/SKILL.md) | Rédige une note sourcée qui présente et vulgarise les méthodes |

Pour les utiliser dans Claude Code, copiez les dossiers voulus dans `.claude/skills/` du projet, ou dans `~/.claude/skills/` pour tous vos projets.
