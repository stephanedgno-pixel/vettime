-- Migration 001 — attribution annuelle manuelle des vacances (issue #10)
-- A appliquer sur une base deja creee depuis docs/schema-v1.sql (v1.1).

ALTER TABLE banques_vacances
    ADD COLUMN IF NOT EXISTS jours_alloues DECIMAL(6,2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS jours_reportes DECIMAL(6,2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS motif_report TEXT,
    ADD COLUMN IF NOT EXISTS version INT NOT NULL DEFAULT 0;

-- Backfill : le solde historique devient l'allocation initiale.
-- Les lignes deja attribuees ne sont pas ecrasees.
UPDATE banques_vacances
SET jours_alloues = solde_actuel,
    jours_reportes = 0
WHERE jours_alloues = 0
  AND solde_actuel <> 0;
