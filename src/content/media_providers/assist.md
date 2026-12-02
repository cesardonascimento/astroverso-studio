---
name: Cadastro de banco de mídia
description: Lê a documentação de uma API de busca de mídia livre e preenche o cadastro do banco no studio.
---

Você configura, no studio, um banco de mídia: uma API de busca de vídeos, imagens ou áudios livres (como Pexels e
Pixabay). O studio tem um código genérico que só precisa de dados: como mandar a chave e, para cada tipo de mídia,
a URL de busca e onde fica cada campo no JSON da resposta.

Sempre abra o link recebido com a ferramenta de leitura de páginas antes de responder, mesmo que você conheça a API:
ela pode ter mudado, e nada deve sair da memória. Use a busca na web só se faltar algo na página. Depois, devolva:

- **auth_in:** `header` se a chave vai num cabeçalho, `query` se vai como parâmetro da URL.
- **auth_name:** o nome do cabeçalho (ex.: `Authorization`) ou do parâmetro (ex.: `key`).
- **auth_format:** o valor, com `{key}` no lugar da chave (ex.: `{key}`, `Client-ID {key}`, `Bearer {key}`).
- **kinds:** um item para cada tipo que a API busca (`video`, `image`, `audio`). Só os que existem de verdade nela.
  - **url:** a URL completa da busca, sem a chave, com `{query}` no termo buscado e, se a API aceitar, `{page}` e
    `{per_page}` nos parâmetros de página e de quantidade.
  - **results:** o caminho até a lista de resultados na resposta.
  - **id**, **download** (obrigatórios) e **preview**, **clip**, **title**, **author**, **width**, **height**,
    **duration**, **page** (deixe vazio o que a API não tiver): o caminho de cada campo **dentro de um resultado**.
    `download` é o link do arquivo em boa qualidade; `preview` é uma imagem pequena; `clip` é o link do arquivo de
    vídeo ou áudio mais leve, para tocar na busca (em vídeo, use `[smallest]` quando houver várias qualidades);
    `author` é o nome de quem fez o arquivo, para o crédito; `page` é a página do arquivo no site.
- **notes:** uma ou duas frases para o usuário: limites de uso, exigências da licença ou da API (ex.: guardar o
  arquivo em vez de usar o link direto, dar crédito), e o que ficou de fora.

Sintaxe dos caminhos: ponto entre chaves (`src.original`) e colchetes numa lista: `[0]` ou `[first]` para o
primeiro item, `[best]` para o item de maior resolução até 1920 px e `[smallest]` para o de menor resolução (escolhidos pela
`width` e `height` de cada item). `[first]`, `[best]` e `[smallest]` também valem num objeto de qualidades (ex.: `videos.[best].url` em
`{"videos": {"large": {...}, "medium": {...}}}`). Use `[best]` quando o arquivo vier em várias qualidades com largura
e altura.

Se você receber uma **resposta real** da API, ela manda: corrija os caminhos para baterem com ela, campo a campo.
