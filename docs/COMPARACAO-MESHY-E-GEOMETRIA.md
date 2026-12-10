# Comparação com Meshy e mudança de prioridade

## O que a captura permite afirmar

A captura enviada mostra Meshy 7.5 Flagship em Alto Detalhe, com 2.291.386
faces triangulares e a opção de adicionar low-poly desativada. O modelo
preserva visualmente volumes e relevos em uma vista 3/4. Não recebemos seu
GLB, portanto a captura não permite medir a traseira, confirmar separação
real de componentes ou distinguir cada detalhe geométrico de relevo por
material. Também não revela a arquitetura/treinamento interno do Meshy.

Nosso controle do gato `70563453-41f7-4c18-99b0-1822614d8890` registra:

- Hunyuan3D-2mv Turbo, revisão `3a761b539b29fe4ff64714813aa9560fd66f5de0`;
- oito passos, seed 12345 e extração octree 256;
- quatro vistas cardinais condicionando a geometria;
- fonte neural salva com 490.578 triângulos;
- modelo principal de cerca de 8.000 triângulos, mais LODs menores;
- materiais com cor base, sem transferência de relevo high-to-low por normal map.

Portanto, o limite baixo NÃO é imposto como número de faces na inferência:
a malha densa existe antes da redução. Mas estamos impondo um orçamento final
fixo e baixo, independentemente da complexidade do objeto, e avaliando cedo
o resultado por essa versão simplificada.

## Comparação interna isolada

`data/experiments/meshy-comparison/high-vs-low-mobile.jpg` compara nossa malha
neural com uma redução genérica da MESMA geometria para 7.996 triângulos.
Câmera e material neutro são iguais. Não usamos o refinamento de rodas nessa
redução para evitar confundir simplificação com substituição por primitivas.

A versão densa tem mais acabamento, mas ainda é aproximada e não reproduz
todos os relevos vistos na captura do Meshy. Isso separa duas limitações:
perda no redutor e insuficiência da reconstrução inicial. Apenas aumentar a
contagem de faces ou subdividir uma superfície não cria detalhes ausentes.

## Evidência externa consultada

A documentação oficial diferencia High Detail de Smart Topology e informa
que a resolução geométrica é definida desde a geração:
https://docs.meshy.ai/en/webapp/image-to-3d

A geração low-poly do Meshy 7.5 mantém o detalhe superficial em um mapa de
normais derivado do modelo detalhado. É um resultado separado do modelo
high-poly, não simplesmente a mesma malha com cores e menos faces:
https://docs.meshy.ai/en/api/models#low-poly-models

A variante padrão oficial do Hunyuan3D-2mv mostra um exemplo com 30 passos
e octree 380, diferente do nosso perfil Turbo. Ainda não foi medida nesta
máquina; não prometer ganho ou viabilidade apenas pela documentação:
https://huggingface.co/tencent/Hunyuan3D-2mv

A edição oficial de TRELLIS.2 informa mínimo de 24 GB de VRAM e testes em
Linux. Isso está além dos 6 GB locais no fluxo oficial; não é uma troca
imediata já validada para a máquina do usuário:
https://github.com/microsoft/TRELLIS.2

## Prioridade revisada

1. Usar a malha densa sem pintura como referência de qualidade. Conferir
   presença, posição, separação e profundidade dos elementos antes de reduzir.
2. Comparar perfis de geração e modelo base, com memória/tempo medidos.
   Começar por maior resolução de extração e uma variante de qualidade
   compatível, sem supor que aumentar passos do Turbo equivale a trocar de
   modelo. Não instalar modelos grandes ou trocar pesos silenciosamente.
3. Preservar a geometria detalhada como mestre e derivar orçamentos por
   plataforma e complexidade. A versão de jogo pode continuar low-poly.
4. Transferir relevo existente do mestre aos LODs por mapas de normais e
   validar o resultado na engine; essa etapa não recupera detalhe ausente
   no mestre. Validar cor e costuras depois de a forma estar boa.
5. Manter comparações dos controles gato, capivara e pescador. Uma imagem
   usada para orientar ajustes já é caso de desenvolvimento, não teste cego.

## Ensaios de faixa concluídos antes da captura

A detecção da faixa por paleta compartilhada e componente alongado passou
nas quatro vistas, sem prescrever a cor azul. Um modelo plano e um curvo
falharam na validação deixando uma vista fora do ajuste. Ambos foram
recusados; resultados revisados em `data/experiments/hat-band-v5`.

Uma seleção de fontes por posição radial ao redor do chapéu gerou novas
manchas na aba/copa e também foi recusada:
`data/experiments/hat-band-v4/coherent-source`.

Um diagnóstico independente comparou projeção direta, sem UV, e o atlas
atual, com as mesmas fontes, posições e normais. As costuras permaneceram;
a diferença média de cor na região do chapéu ficou em aproximadamente
0,0023–0,0028 na escala 0–1. Isso não é uma prova de que UVs nunca causam
problemas, mas indica que neste defeito do chapéu a origem principal é a
projeção/correspondência das fontes, e não somente a resolução do atlas.
Evidência: `data/experiments/hat-band-uv-diagnostic`.

Esses testes e correções de robustez continuam úteis. Não substituem a
necessidade de uma reconstrução densa melhor e de preservar seu relevo na
otimização. Nenhuma variante recusada foi ativada no fluxo padrão.
