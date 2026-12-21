# Revisão independente e leitura cega

Considere quando a equipe já conhece demais o roteiro, quando a ação de uma demo pode ser confundida com o resultado, quando há uma nova linguagem visual ou quando o destino exige compreensão sem som. Para corrigir um erro de texto, conferir arquivo ou exportar versão aprovada, faça só a conferência pertinente. A revisão não abre outra etapa de aprovação.

## Obter uma leitura sem dar a resposta

1. Guarde para você a ação que deveria ser reconhecida, o que ainda precisa ficar em aberto e o quadro da evidência. Escolha um recorte curto com contexto suficiente antes e depois. Pense na pergunta real do espectador.
2. Use apenas mídia autorizada nesse ambiente. Gere uma prancha em pasta de teste local com nome neutro. Preserve textos que pertencem à prova, como um estado de interface. Para testar narrativa puramente visual, prefira uma prévia já disponível sem legendas explicativas. O script descarta som, legendas externas e metadados. Texto gravado na imagem permanece. Inspecione a prancha antes de usá-la. Não exponha material restrito, nomes sensíveis, dados pessoais ou segredos.
3. Quando houver revisão independente disponível e permitida, use um agente novo sem histórico (`fork_turns="none"`) ou um revisor já autorizado sem briefing. Forneça apenas a prancha na ordem de exibição. Não dê nome do projeto, transcrição, resultado esperado, legenda extra, critérios de aprovação ou pistas do erro. Não envie nada a terceiros. Não use o próprio agente que preparou o material como se fosse independente.
4. Exemplo de pedido neutro ao agente. “Examine somente estes quadros em ordem de leitura, da esquerda para a direita e de cima para baixo. O que aconteceu, em que ordem e o que ainda não dá para concluir? Cite as imagens em que se baseou, contando de 1. Não pesquise nem altere arquivos.”
5. Compare a resposta com a intenção só agora. Se um passo faltou, veja o trecho original antes de mudar a montagem. Uma amostra esparsa pode ocultar o gesto. Aumente a densidade ou veja a sequência contínua. Se o problema persistir, teste uma variável no recorte autorizado e confira de novo. Para repetir às cegas, use um leitor novo. Se faltar isolamento, identifique como revisão própria sem som. Uma inferência de IA não equivale a teste com público ou aprovação criativa.

## Gerar a prancha

Da pasta da skill, forneça um vídeo local e um caminho JPEG novo em diretório existente. O primeiro quadro decodificado é zero. No exemplo entram 16 amostras igualmente espaçadas em 226 quadros, incluindo os extremos.

```sh
python3 -B scripts/blind_sheet.py corte.mp4 teste/01.jpg --start 1300 --frames 226 --count 16 --cols 4
```

O JSON em stdout contém o número da célula, o quadro e o tempo reportado pelo FFmpeg em segundos. Guarde esse mapa separado da prancha. Use até 36 amostras por folha. Para um trecho maior, use folhas consecutivas. Em arquivo de taxa variável, confirme os timestamps e a correspondência com a timeline. Para material HDR ou anamórfico, prefira uma prévia adequada de revisão em pixels quadrados. Não avalie cor final, duração das pausas, interpolação ou som pela prancha.

## Outras verificações, conforme o risco

- **Técnica**. Confira sincronismo, pontos de contato, mudanças sem intenção, início e fim de cada plano no render e o arquivo de entrega quando solicitado.
- **Movimento**. Isole o foco e compare gráficos e deslocamento projetado, seguido da passagem completa com som. Um leitor de imagens estáticas não atesta fluidez.
- **Estilo**. Compare com a referência e o guia do cliente depois da leitura independente. Diferencie uma divergência técnica de uma preferência estética.

Use a quantidade de revisão que resolve o risco. Se a análise for o único pedido, apresente o achado com a evidência, sem alterar o corte. Se um teste foi dispensado ou ficou inconclusivo, não declare que passou.
