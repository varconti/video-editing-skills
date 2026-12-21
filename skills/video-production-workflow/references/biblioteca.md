# Biblioteca de motion por cliente

No início de um trabalho recorrente, identifique a raiz privada de produção **daquele cliente**, compartilhada entre projetos da mesma conta. Confira o briefing, a identidade e o feedback vigente. Procure primeiro um catálogo, manifesto ou projeto de referência que já cumpra essa função. Se houver, consulte e mantenha essa fonte. Evite um segundo índice. O agente faz a busca e o registro, sem exigir o preenchimento manual de fichas.

## Consultar antes de reconstruir

Exemplos fictícios a partir da pasta da skill. Use um ID estável e a mesma raiz em todos os projetos da conta. A consulta funciona mesmo sem catálogo e não grava nada.

```bash
python3 scripts/client_motion.py find --root '/producao/exemplo' --client exemplo
python3 scripts/client_motion.py find --root '/producao/exemplo' --client exemplo --kind ui --query 'clique menu'
python3 scripts/client_motion.py find --root '/producao/exemplo' --client exemplo --id abrir-menu --version v03
```

Busque por função na cena. O filtro de palavras exige todos os termos e ignora acentos. Categorias disponíveis em `--kind` incluem `ui`, `gesto`, `camera`, `som`, `transicao`, `tipografia`, `textura` e `outro`. Compare o disparo, a direção do olhar, a curva, o ritmo e o som com o que o plano atual exige. Confira o trecho no projeto original e as dependências. Se a escolha couber e os direitos permitirem, trabalhe sobre uma cópia dentro da nova versão. No mapa de cenas existente, indique o ID, a versão e a parte editável escolhida.

Cada resultado é histórico. **Uma aprovação antiga não autoriza novo uso, envio ou publicação.** Confirme restrições e eventuais revisões posteriores. Não escolha automaticamente a última versão. Se nada servir, siga a direção do projeto.

O campo `source_state` compara o SHA-256 do arquivo principal. `match` indica bytes iguais. `changed`, `missing` e `blocked` indicam mudança, ausência ou acesso impedido. Nesses casos, localize a fonte verificada antes de usá-la como referência aprovada. A comparação não cobre mídia vinculada, fontes, plugins ou outros módulos. O código de saída é 0 para gravação ou todos os resultados com fonte igual, 1 para consulta vazia ou com divergência e 2 para erro.

## Registrar somente uma decisão explícita

Depois de conferir a aprovação da versão e do trecho na fonte original, registre apenas metadados técnicos na pasta privada da conta. Aprovação do filme inteiro não estabelece que cada componente seja um padrão. Testes, preferências presumidas e itens em discussão ficam fora. Guarde somente a referência curta da decisão, como sistema e ID de comentário. Não copie mensagens, credenciais, URLs assinadas, mídia ou dados pessoais. Use uma pasta fora da entrega pública e um caminho relativo até o editável preservado.

```bash
python3 scripts/client_motion.py add --root '/producao/exemplo' --client exemplo --init \
  --id abrir-menu --version v03 --kind ui --source 'demo-v03/src/Menu.tsx' --part Menu \
  --use 'Abrir o menu no clique, frear em 8 quadros a 24 fps' \
  --limits 'Aprovação restrita à demo interna v03, sem trilha' \
  --approved-on 2026-09-14 --evidence review:comentario-204 --confirmed
```

Use `--init` só na primeira gravação após confirmar que não existe biblioteca equivalente. `--confirmed` declara que a aprovação e o editável foram conferidos. O script não autentica decisões ou examina camadas. O arquivo local `.client-motion.json` vincula a raiz a um cliente. A gravação preserva o histórico e recusa repetir ID e versão. Acrescente outra versão somente após a aprovação correspondente. Não cadastre ativos de outras contas nem inclua o índice na entrega.
