---
name: Categorias
description: Os nichos de conteúdo achados nos estudos de Assuntos e as melhores combinações de país e rede para cada um, calculadas com os estudos atuais, sem pesquisa nova.
top: 5
money_margin: 25
weights:
  value: 40
  network: 30
  country: 20
  hype: 10
---
A nota de cada combinação é a média ponderada das partes que existem: o valor da categoria (do estudo de Assuntos do
país), o potencial do país (do estudo de Países), a monetização da rede (do estudo de Redes) e o quanto os assuntos
da categoria estão em alta naquele país e rede (do estudo de Assuntos do país). Uma parte sem estudo fica de fora da
média e aparece como aviso.

Dinheiro primeiro: a nota de dinheiro de uma combinação é a média do valor da categoria e da monetização da rede (as
que existirem). A nota final nunca passa da nota de dinheiro mais a margem (`money_margin`): um público bombando que
não paga não sobe no ranking por causa do hype.
