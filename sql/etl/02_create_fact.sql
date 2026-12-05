
-- ============================================
-- FRAUD DETECTION DW
-- 02 - CREATION DE LA TABLE DE FAITS
-- ============================================

CREATE TABLE IF NOT EXISTS dw.fait_transaction (

    -- Identifiant de la transaction
    transaction_id BIGINT PRIMARY KEY,

    -- Temps de la transaction
    transaction_dt BIGINT NOT NULL,
    date_id BIGINT NOT NULL,

    -- Cles etrangeres vers les dimensions
    carte_id BIGINT NOT NULL,
    produit_id BIGINT NOT NULL,
    appareil_id BIGINT NOT NULL,
    email_id BIGINT NOT NULL,
    identite_id BIGINT NOT NULL,

    -- Mesures
    transaction_amt NUMERIC(18,2) NOT NULL,
    is_fraud SMALLINT NOT NULL,

    -- Contraintes d'integrite referentielle
    CONSTRAINT fk_fait_temps
        FOREIGN KEY (date_id)
        REFERENCES dw.dim_temps(date_id),

    CONSTRAINT fk_fait_carte
        FOREIGN KEY (carte_id)
        REFERENCES dw.dim_carte(carte_id),

    CONSTRAINT fk_fait_produit
        FOREIGN KEY (produit_id)
        REFERENCES dw.dim_produit(produit_id),

    CONSTRAINT fk_fait_appareil
        FOREIGN KEY (appareil_id)
        REFERENCES dw.dim_appareil(appareil_id),

    CONSTRAINT fk_fait_email
        FOREIGN KEY (email_id)
        REFERENCES dw.dim_email(email_id),

    CONSTRAINT fk_fait_identite
        FOREIGN KEY (identite_id)
        REFERENCES dw.dim_identite(identite_id),

    -- Verification de l'indicateur de fraude
    CONSTRAINT chk_is_fraud
        CHECK (is_fraud IN (0, 1)),

    -- Verification du montant
    CONSTRAINT chk_transaction_amt
        CHECK (transaction_amt >= 0)
);
