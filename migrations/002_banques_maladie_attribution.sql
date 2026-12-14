-- Migration 002 - attribution annuelle et cash-out maladie (issue #11)
-- A appliquer apres la migration 001 (banques de vacances).

ALTER TABLE banques_maladie
    ADD COLUMN IF NOT EXISTS jours_alloues DECIMAL(6,2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS cash_out_du DECIMAL(6,2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS version INT NOT NULL DEFAULT 0;

-- Backfill technique : initialise la trace d attribution sans toucher au solde.
-- Ce n'est PAS necessairement l'allocation annuelle historique reelle : elle
-- n'etait pas tracee avant l'issue #11. Les soldes negatifs donnent
-- jours_alloues = 0. Aucun cash-out n'est deduit de cette initialisation.
UPDATE banques_maladie
SET jours_alloues = CASE WHEN solde_actuel > 0 THEN solde_actuel ELSE 0 END,
    cash_out_du = 0,
    version = 0
WHERE jours_alloues = 0
  AND solde_actuel <> 0;
