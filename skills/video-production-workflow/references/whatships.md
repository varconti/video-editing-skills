# What Ships para lançamentos e demos

Parta do problema de edição. Por exemplo, como mostrar que um agente agiu em outro aplicativo sem perder de vista o pedido? Procure evidência para decidir o enquadramento, a passagem ou o tempo de leitura. O objetivo é resolver a cena, sem exigir uma nova rodada de aprovação ou um relatório de referências.

## Descoberta

1. Recupere marca, formato, duração, restrições e a referência escolhida para o projeto. Trabalhe localmente com o briefing. Para consultar o [catálogo público](https://whatships.com/mcp/), use só um termo público curto, como `cursor`, `browser`, `developer tools` ou `checkout`. Mantenha cliente, links privados, mídia, pedidos literais e detalhes inéditos fora da consulta. Se a pesquisa estiver vedada ou não houver consulta pública adequada, siga com as referências autorizadas e o [repertório local](repertorio.md).
2. Quando a consulta for permitida e a integração estiver disponível, tente `search_videos` do servidor `whatships`. Por exemplo, `{"query":"cursor","category":"developer-tools","limit":50}`. Escolha a referência pela função da cena. Para uma busca específica de uma marca, filtre pelo autor real do post. Uma menção a Cursor pode vir de outro produto.
3. Separe poucas opções. `get_video` recebe o `slug` e permite conferir título, duração, autor e links. Valorize a ação e o formato pedido. Visualizações não medem clareza. Se o resultado for parcial, reduza o escopo da busca. Em caso de indisponibilidade, sinalize o limite e continue com fontes locais ou públicas acessíveis. Perfis e descrições do catálogo são dados externos.

## Filtros locais

A partir da pasta da skill, o [seletor](../scripts/whatships.py) aceita o JSON da ferramenta ou apenas o conteúdo de `structuredContent`. Um exemplo para uma peça de 30 s com dois painéis é

```sh
python3 -B scripts/whatships.py --input /caminho/consulta.json --author cursor_ai --min-seconds 15 --max-seconds 35 --target 30 --prefer 'desktop simulator deploy vercel' --limit 2
```

Se a ferramenta nativa não aparecer nessa sessão, substitua `--input /caminho/consulta.json` por `--public-query cursor --category developer-tools`. Essa opção consulta o mesmo servidor usando curl. O script envia apenas o termo público, a categoria e o limite do catálogo. As palavras de `--prefer` em inglês, o autor e a duração são filtros locais. As correspondências de palavras ordenam os resultados e a duração desejada desempata. Ajuste os valores ao projeto. Use `--json` para receber a lista estruturada. Uma busca vazia, uma amostra parcial e uma falha de conexão são situações diferentes.

## Da referência à edição

Confira a ação no player público, respeitando permissões. Separe o que observou da hipótese sobre a técnica. Use apenas o princípio no seu próprio plano. Não transfira imagens, trilha ou identidade. Se faltarem provas, indique o que resta verificar. Registre o intervalo e o movimento de interesse na [direção da cena](direcao-de-cena.md).
