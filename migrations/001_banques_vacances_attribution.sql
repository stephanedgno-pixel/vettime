-- Migration 001 - attribution annuelle manuelle des vacances (issue #10)
-- A appliquer sur une base deja creee depuis docs/schema-v1.sql (v1.1).

ALTER TABLE banques_vacances
    ADD COLUMN IF NOT EXISTS jours_alloues DECIMAL(6,2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS jours_reportes DECIMAL(6,2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS motif_report TEXT,
    ADD COLUMN IF NOT EXISTS version INT NOT NULL DEFAULT 0;

-- Backfill technique : initialise la trace d attribution pour les lignes
-- existantes. Ce n'est PAS necessairement l'allocation annuelle historique
-- reelle : elle n'etait pas tracee avant l'issue #10. Les soldes negatifs
-- (corrections de paie) donnent jours_alloues = 0. solde_actuel n'est jamais
-- modifie. Les lignes deja attribuees ne sont pas ecrasees.
UPDATE banques_vacances
SET jours_alloues = CASE WHEN solde_actuel > 0 THEN solde_actuel ELSE 0 END,
    jours_reportes = 0
WHERE jours_alloues = 0
  AND solde_actuel <> 0;
