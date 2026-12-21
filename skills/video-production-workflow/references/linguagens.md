# Direção visual para um roteiro já definido

Quando a direção estiver aberta, escolha pelo que o público precisa perceber. Mantenha no [mapa de cena](tools.md) a fala, o texto, a duração, os eventos reais e a prova do resultado. Experimente o tratamento em uma versão do trecho. Preserve marca, enquadramentos obrigatórios e escolhas aprovadas.

## Sete caminhos para a cena

| Linguagem e uso | Câmera, movimento e peso | Tipografia, luz e superfícies | Som e limite |
|---|---|---|---|
| **Product Launch** · apresentar uma novidade | Acompanhe um cartão do conjunto até a vista frontal. Faça os vizinhos girarem em sequência e freie antes da leitura. | Use o título da marca como ponto fixo. Deixe o reflexo percorrer a borda rígida do cartão, longe do texto. | Acentue a chegada do cartão principal. Corte a sequência de giros se ela atrasar a demonstração. |
| **SaaS Demo** · provar o efeito de uma ação | Mantenha gesto e resposta no mesmo campo. Se precisar aproximar, termine o movimento antes do clique. | Conserve a tipografia e as cores da captura. Use fundo fosco e luz uniforme. Restrinja o desfoque às áreas em deslocamento. | Separe o toque da confirmação. Só sinalize sucesso no estado real do produto. |
| **Kinetic Typography** · destacar uma virada na fala | Fixe a câmera e a linha de base. Revele a palavra decisiva por máscara e desacelere até o repouso na sílaba forte. | Varie peso ou escala dentro da família aprovada. Mantenha trama e luz no fundo, com contornos de letra limpos. | Teste uma pausa na trilha. Se a animação competir com a legenda, preserve a leitura da frase. |
| **Cinematic Motion** · ligar uma ação humana ao produto | Siga a direção e a velocidade do gesto de um plano ao outro. Respeite a inércia da câmera e a profundidade do ambiente. | Coloque o título na área livre do quadro. Prolongue a luz da filmagem na arte e preserve a textura da pele. | Antecipe o ambiente seguinte no corte. Evite somar desfoque ao que a lente já registrou. |
| **Particle Animation** · revelar relação entre duas formas | Escolha o ponto de desprendimento. Siga o fluxo até a segunda forma e recue quando a silhueta puder ser reconhecida. | Ilumine as partículas pela lateral. Controle dispersão e atração separadamente. Deixe rótulos e logo final em camadas nítidas. | Use ar na dispersão e silêncio na leitura. Reduza densidade se a compressão fizer a imagem cintilar. |
| **Experimental Mixed Media** · criar ritmo em uma montagem curta | Mantenha o ponto de interesse registrado entre cortes. Alterne foto, tinta e retícula sobre o mesmo contorno, preservando a direção do gesto. | Fixe posição e escala do título. Ajuste contraste conforme o fundo e faça a textura acompanhar a superfície. | Marque as mudanças de frase musical. Se o olho precisar procurar o título, estabilize o fundo nessa região. |
| **3D Product Animation** · explicar volume, encaixe ou acabamento | Orbite para revelar uma face oculta. Respeite eixo, contato e massa das peças. Deixe a câmera parar antes do encaixe. | Use luz rasante para mostrar relevo e sombra de contato para indicar apoio. Ponha a legenda fora da silhueta. | Sincronize o ataque ao contato. Confira proporções e materiais com a referência oficial antes de mostrar um detalhe técnico. |

Preserve controles independentes de texto, câmera, máscaras, luz e som. Em simulações, guarde a semente e os parâmetros junto da cena editável para repetir o mesmo movimento após uma revisão. Um trecho de referência orienta a decisão, sem transportar ativos ou identidade de outra marca.

## Quinze tratamentos do catálogo

As sete linguagens definem a função do plano. Escolha o acabamento pelo assunto e pelos limites da marca. As fichas do [MG Styles 15](https://github.com/Vincentwei1021/mg-styles-15#the-15-styles) no [repertório](repertorio.json) associam cada tratamento a duas linguagens e trazem decisões de movimento, material, som e revisão. As aplicações são propostas locais. O link em cada ficha abre a referência pública.

```sh
python3 -B scripts/repertorio.py --estilos --lista
python3 -B scripts/repertorio.py --linguagem "SaaS Demo" interface --json
python3 -B scripts/repertorio.py --estilos evento
python3 -B scripts/repertorio.py --id mg-12-aurora-glass
```

Ao experimentar, mantenha o mesmo gesto, duração, prova e faixa de áudio. Para uma demo compare, por exemplo, o estado ativo em vetor plano com o mesmo cartão sob luz difusa. Para um evento compare a foto recortada e o título geométrico. No mapa registre o identificador escolhido em `styleId` na cena da versão em teste. Aplique o material à camada adequada e preserve áudios e controles editáveis. Adapte o som após escolher o tratamento. Só registre uma preferência de cliente quando houver evidência de aprovação.

## A/B de uma ação de interface

Na [demo pública My Career da Nexfield](https://www.youtube.com/watch?v=XrBYCcsLNlQ&t=161s), o cursor aciona “Add a skill” e “Motion” aparece ao lado das habilidades anteriores. O teste abaixo é uma proposta para uma cena própria com ação equivalente.

**A** · Mantenha o cartão inteiro em quadro, com câmera fixa.

**B** · Aproxime a câmera até enquadrar botão e lista juntos. Complete a aproximação antes do clique e segure até a saída. Preserve o mesmo material, marca, texto, áudio e duração de A.

Veja em tamanho de celular, primeiro sem som. É possível identificar qual item entrou e em qual lista? Confira com a mix original. Se o plano aberto já der a resposta ou a aproximação eliminar contexto, fique com A. Anote a escolha em `focus` ou `curve` na mesma cena.

## Estudo de partículas com Three.js

Para emissão, volume e rastros em uma cena iluminada, consulte [modelagem por referência](studio.md). Para controlar a interpolação exata entre silhuetas, use o módulo de posições abaixo.

O [módulo de posições XYZ](../scripts/particle_check.mjs) transforma um anel em um sinal de confirmação. Use em uma ilustração quando o contexto justificar. Em uma demo, preserve a confirmação da interface real. Para experimentar, copie o módulo para a pasta do estudo que já tenha `three` e use este exemplo em um arquivo vizinho.

```js
import * as THREE from 'three';
import { particleCheck } from './particle_check.mjs';

const sample = particleCheck({ count: 2800, seed: 7, start: 12, end: 42 });
const position = new THREE.BufferAttribute(sample(0), 3).setUsage(THREE.DynamicDrawUsage);
const geometry = new THREE.BufferGeometry().setAttribute('position', position);
export const points = new THREE.Points(geometry, new THREE.PointsMaterial({ size: 0.012 }));
export function update(frame) {
  sample(frame, position.array);
  position.needsUpdate = true;
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();
}
```

Adicione `points` à cena e chame `update(frame)` a cada quadro inclusive em buscas para trás. Ajuste início e fim aos eventos locais e ao fps. A semente fixa preserva as trajetórias. Câmera, escala, material, luz, composição e saída com alfa ficam a cargo da cena. Avalie as partículas em movimento no tamanho final. Para um objeto físico com reflexos, oclusões ou contato, use geometria e iluminação adequadas em Blender ou Three.js e preserve os passes necessários à edição.
