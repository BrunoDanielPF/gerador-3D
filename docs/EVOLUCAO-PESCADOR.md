# Evolução do pescador: acessórios finos, LODs e aplicação do refinamento

## O que mudou

O controle independente `51cb8f87-31cc-4fc8-8b59-4301d137d102` foi preservado.
Este ciclo é desenvolvimento/regressão: o pescador já orientou ajustes e não
é mais uma imagem desconhecida para avaliar generalização.

1. A preparação conserva acessórios alongados ligados ao objeto quando o
   fundo da célula é comprovadamente claro e uniforme. A imagem original
   fornece os pixels restaurados: não se reutiliza RGB zerado pelo removedor
   de fundo. Lacunas entre vara e corpo não são preenchidas. A recuperação
   exclui componentes concentrados na faixa do chão, evitando restaurar
   sombras de botas/pneus. Fundo escuro/texturizado mantém o fluxo anterior.
2. A redução genérica de fontes fechadas e orientadas agora usa a mesma
   validação sólida e por coordenadas exatas que já protegia o refinamento
   das rodas. Fontes abertas não são fechadas por suposição. A dependência
   `manifold3d==3.3.2` foi incluída também na instalação 3D básica e no lock.
3. Quando o refinamento de olhos fechados é pedido, o alinhamento regional
   inteiro fica condicionado à validação dos traços exigidos. A ausência de
   máscaras também leva à recusa; não reativa silenciosamente o método
   antigo de focinho. Não é um classificador geral de humanos/animais. Sem
   essa opção, o caminho legado continua disponível e tem seus limites.

## Comparação que separa os efeitos

| Caso | Geração | Forma/entrada |
| --- | --- | --- |
| Controle independente | `51cb8f87-31cc-4fc8-8b59-4301d137d102` | Original congelado |
| Mesmo volume | `82d4c00f-24d8-4f39-a687-7077df027b15` | Volume e referências antigos; nova validação de LOD e recusa do alinhamento regional |
| Nova reconstrução | `6763ba43-250c-4761-9c2d-e7c7f66817d6` | Referências com a vara preservada; mesmas novas regras de refinamento |

As comparações usam as mesmas câmeras de inspeção do controle, sem alterar
pose da câmera entre colunas para favorecer o candidato. Os renders vêm dos
GLBs exportados. Não houve retoque de forma ou pintura nas imagens.

No mesmo volume, a marca de rosto no chapéu desapareceu na vista lateral
inspecionada após a recusa da projeção regional. A superfície da frente do
rosto ainda tem defeitos: a correção não equivale à segmentação completa de
chapéu, barba e cabeça. Na nova reconstrução, a vara ficou visualmente mais
contínua e a silhueta do chapéu mais coerente. Persistem costuras, irregularidade
na vara, geometria aproximada das mãos e pintura sobre limites de partes.
Não há medição física de espessura/posição nem prova de fidelidade total.

A nova geração levou 154,7 segundos, com fonte de 224.166 triângulos. Não
comparar esse tempo com 43,9 s do ensaio em cache como aceleração da IA:
no ensaio em cache não foi refeita a inferência neural.

## Topologia verificada depois de textura e GLB

| Caso | Triângulos principal / LOD 1 / LOD 2 | Arestas não manifold |
| --- | --- | --- |
| Controle | 8.000 / 4.000 / 2.000 | 2 / 5 / 0 |
| Mesmo volume refinado | 7.998 / 3.996 / 1.996 | 0 / 0 / 0 |
| Nova reconstrução | 7.972 / 3.986 / 1.998 | 0 / 0 / 0 |

Os três níveis refinados ficaram fechados, com orientação consistente.
Principal, dois LODs e colisão importaram no Godot 4.7.1 em ambos os ensaios.
Isso comprova a passagem dessas verificações; não comprova ausência de toda
interseção entre peças ou qualidade suficiente para rig/animação.

## Variantes recusadas e regressões

A primeira versão de recuperação revelou dois problemas no próprio teste:
RGB transparente zerado gerava regiões pretas ao restaurar alfa; preencher
lacunas fechava o espaço vazio entre vara, chapéu e mão. Ambos foram corrigidos
antes da reconstrução final, com testes que preservam cor original e lacunas.

O primeiro ensaio também recuperava sombras dos veículos. A primeira restrição
da faixa do chão resolveu quase todas as vistas, mas uma sombra da capivara
em 3/4 permanecia conectada a um componente com início mais alto. A regra
final considera também a proporção dos pixels na faixa do chão. Os ensaios
recusados foram mantidos em `fisher-refinement-v1` e `fisher-refinement-v2`.

A restrição final foi feita depois da preparação da reconstrução v3. As oito
imagens do pescador foram preparadas novamente com o código final e comparadas
pixel a pixel às usadas na geração: todas idênticas. Evidência em
`data/experiments/fisher-refinement-v3/preparation-equivalence.json`. Não
alegamos que todos os hashes de código ficaram congelados neste ciclo de
implementação; o teste independente anterior permanece intacto.

A preparação do gato foi conferida na variante com exclusão do chão: nenhum
pixel de baixa confiança foi recuperado e os componentes de sombra identificados
foram recusados. Na capivara, a regra final também não recuperou pixels de
baixa confiança nas oito vistas. As máscaras foram inspecionadas; não refizemos
as duas reconstruções neurais completas dos veículos nesta rodada.

Regressão completa de refinamento em cache da capivara:
`e9ef808c-3c26-45d9-b329-723251e233b8`. A proteção de olhos e o alinhamento
regional continuaram aplicados, como no controle válido. Os três LODs ficaram
fechados (7.996 / 3.998 / 1.988) e os três GLBs e a colisão importaram no Godot.

## Arquivos e verificações

- Comparação para celular: `data/experiments/fisher-refinement-v3/comparison-mobile.jpg`.
- Comparação de três condições: `data/experiments/fisher-refinement-v3/ablation.jpg`.
- Resultados: `data/experiments/fisher-refinement-v3/result.json`.
- Controle em cache: `data/experiments/fisher-refinement-v1/cached/topology.json`.
- Regressão da capivara: `data/experiments/fisher-refinement-v3/capy-regression/result.json`.

72 testes Python e 14 JavaScript passaram. Os novos casos cobrem restauração
da cor original, preservação do vazio, rejeição de sombra ligada a um componente
que começa acima do chão, fallback de fundo não uniforme, validação genérica
de redução e recusa de alinhamento sem traços/máscaras validados.

## Limites e próxima melhoria

A recuperação depende de fundo claro uniforme, contraste e conexão ao objeto.
Acessórios soltos, muito claros, curtos ou próximos ao chão podem continuar
sendo perdidos. Uma máscara/fundo transparente fornecido pelo usuário e revisão
visual das oito entradas continuam direções úteis para reduzir essa incerteza.

O próximo refinamento visual precisa separar cabeça, chapéu, barba, roupa,
mãos e acessório no espaço 3D e nas imagens. A recusa de um alinhamento
inadequado evita uma regressão, mas não resolve a pintura por parte para o
humano. A vara deve manter sua própria identidade e geometria simples quando
houver correspondência suficiente entre vistas. Só depois, preparar pivôs,
partes móveis e rig, sem confundir malha fechada com malha pronta para animar.
