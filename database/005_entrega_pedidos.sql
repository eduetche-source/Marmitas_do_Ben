-- Entrega do pedido avulso, separada do pagamento: um pedido pode ser
-- entregue antes de ser pago (e vice-versa).
-- entregue_em vazio (NULL) = ainda nao entregue; preenchido = quando foi entregue.
-- Re-executavel: pode rodar mais de uma vez sem erro.

ALTER TABLE pedidos_avulsos
    ADD COLUMN IF NOT EXISTS entregue_em TIMESTAMP NULL;
