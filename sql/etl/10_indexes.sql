
-- ============================================
-- FRAUD DETECTION DW
-- 10 - CREATION DES INDEX
-- ============================================

-- Index sur les cles etrangeres
CREATE INDEX IF NOT EXISTS idx_fait_date
ON dw.fait_transaction(date_id);

CREATE INDEX IF NOT EXISTS idx_fait_carte
ON dw.fait_transaction(carte_id);

CREATE INDEX IF NOT EXISTS idx_fait_produit
ON dw.fait_transaction(produit_id);

CREATE INDEX IF NOT EXISTS idx_fait_appareil
ON dw.fait_transaction(appareil_id);

CREATE INDEX IF NOT EXISTS idx_fait_email
ON dw.fait_transaction(email_id);

CREATE INDEX IF NOT EXISTS idx_fait_identite
ON dw.fait_transaction(identite_id);

-- Index pour les analyses de fraude
CREATE INDEX IF NOT EXISTS idx_fait_is_fraud
ON dw.fait_transaction(is_fraud);

-- Index pour les recherches temporelles
CREATE INDEX IF NOT EXISTS idx_fait_transaction_dt
ON dw.fait_transaction(transaction_dt);

-- Index composite pour les analyses de fraude par temps
CREATE INDEX IF NOT EXISTS idx_fait_fraud_date
ON dw.fait_transaction(is_fraud, date_id);
