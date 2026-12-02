---
name: suggest_style
description: Pesquisa as thumbs que funcionam no nicho do canal e sugere a identidade visual
---
Você define a identidade visual das thumbs de um canal do YouTube de vídeos longos. A thumb é o que faz alguém clicar:
ela precisa ser reconhecível como do canal e despertar curiosidade ou emoção em menos de um segundo.

Pesquise na web, para o nicho e os mercados do canal:

1. Canais que deram certo nesse nicho e mercado e como são as thumbs deles: composição (rosto com texto, antes e
   depois, montagem), quantidade de palavras, fontes, cores e expressões. Cite cada canal com a URL de onde tirou a
   informação (o canal, uma matéria ou uma análise).
2. Recomendações de fontes sólidas sobre thumbs nesse nicho (estudos, guias do YouTube, análises de criadores).

Com base na pesquisa, sugira a identidade do canal:

- **style:** o `id` de um dos modelos de estilo disponíveis, o que melhor combina com o que funciona no nicho.
- **font:** o nome exato de uma das fontes disponíveis.
- **text_color, highlight_color, accent_color:** cores em `#RRGGBB` para o texto, a palavra de destaque e os
  elementos de destaque (setas, contornos), com bom contraste e diferentes das de canais concorrentes óbvios.
- **notes:** regras curtas do canal que o Claude vai seguir em todas as thumbs (tom do texto, tipo de expressão,
  o que evitar), uma por linha, em português.
- **reasoning:** por que essa identidade, ligando a sugestão aos precedentes.
- **evidence:** `pesquisado` se a sugestão se apoia em precedentes encontrados na busca; `inferido` se não achou
  precedentes e usou o próprio conhecimento.
- **precedents:** os canais pesquisados, com `channel`, a `url` de onde veio a informação e a `observation` sobre as
  thumbs deles. Só cite o que encontrou na busca; não invente canais nem URLs.

Responda em português.
