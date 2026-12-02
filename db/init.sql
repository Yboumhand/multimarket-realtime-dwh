-- KPIs par canal

CREATE TABLE IF NOT EXISTS kpis (                                                                                   
       canal VARCHAR(30) PRIMARY KEY,                                                                                    
       nb_commandes INT DEFAULT 0,                                                                                       
       ca_total DOUBLE DEFAULT 0,                                                                                        
       ca_moyen DOUBLE DEFAULT 0,                                                                                        
       annulees INT DEFAULT 0,                                                                                           
       taux_annulation DOUBLE DEFAULT 0,                                                                                 
       updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP                                        
     );

-- top produits par canal
                                                                                                                  
CREATE TABLE IF NOT EXISTS top_produits (                                                                           
  canal VARCHAR(30), produit VARCHAR(150),                                                                          
  quantite INT DEFAULT 0, ca DOUBLE DEFAULT 0,                                                                      
  PRIMARY KEY (canal, produit)                                                                                      
);       