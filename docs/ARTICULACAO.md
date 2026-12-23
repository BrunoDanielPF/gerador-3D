# Reconstrução por componentes e articulação

## Fluxo de geração

Em **Hunyuan multivista**, o modo de jogos oferece **Preparar peças animadas**. A opção é incompatível com substituição de rodas, faces planas e mapas normais. Para cada nível aprovado, **Ver movimento** carrega o GLB e **Pausar movimento** interrompe o clipe. O ZIP contém os arquivos motion-0.glb, motion-1.glb e motion-2.glb junto aos modelos estáticos. No Godot 4, o AnimationPlayer da cena importada oferece o clipe Motion, de dois segundos. A troca de nível é manual.

1. Grounding DINO Tiny examina as oito vistas da prancha antes da inferência. Duas consultas separam objetos gerais de atributos locais. O modelo Hunyuan continua a estimar um volume conjunto a partir das quatro vistas cardinais.
2. A geometria densa recebe uma cópia normalizada. As caixas são alinhadas à silhueta de cada câmera. A referência frontal fornece a textura provisória para localizar as linhas de separação. Os cortes sólidos no mestre determinam as peças e os pivôs antes da redução. O modelo neural não foi retreinado para gerar objetos isolados.
3. O mesmo plano de corte é aplicado a cada malha texturizada. A tampa gira sobre a borda traseira e o corpo recebe uma cavidade interna de dimensões estimadas. O volume retirado é contabilizado separadamente. Cortes que atravessam a parede são recusados. As superfícies expostas usam amostras do atlas.
4. Os níveis precisam conservar a silhueta em repouso (IoU mínima 0,999), a cor na área comum (erro médio absoluto até 0,005), o volume descontada a cavidade (erro relativo até 0,00001) e a interseção amostrada com o corpo abaixo de 0,1%. Uma recusa em qualquer nível retém o conjunto animado. Os arquivos estáticos continuam disponíveis.
5. Cada vértice da variante animada recebe peso unitário em um osso. O arquivo inclui as matrizes de pose de referência e rotações por quatérnios. O corpo fica fixo. A movimentação cobre as rodas, a cabeça com chapéu ou a tampa, conforme a geometria.

## Identificação semântica

![Caixas do detector nas imagens originais do pescador](images/articulation/features.png)

A figura exibe a detecção de maior escore de cada classe selecionada. O pescador apresentou indícios de braço em cinco vistas, perna em oito, mão em seis, vara em cinco, bolsa em três, nariz em duas e boca em cinco. As vistas traseiras são excluídas dos indícios faciais. O cachecol apareceu em sete vistas de cada veículo. O relatório agrupa candidatos com escore acima de 0,25 em duas ou mais vistas. Uma categoria pode aparecer em posições erradas. O sistema ainda não estabelece identidade esquerda/direita de membros ou olhos. Membros, acessórios e marcas faciais permanecem diagnósticos.

## Comparação com os controles

O [estudo anterior](PECAS-RIGIDAS.md) calculava as peças após a exportação de um único nível. Agora os quatro controles usam as pranchas originais, os mestres existentes e os mesmos três níveis congelados de 24.000, 12.000 e 6.000 triângulos. A tabela registra a contagem final após os cortes. Os limites de triângulos da malha estática não se aplicam à geometria adicional.

| Modelo | LOD 0 | LOD 1 | LOD 2 | Peças móveis |
| --- | ---: | ---: | ---: | --- |
| Pescador | 24.512 | 12.370 | 6.290 | Cabeça e chapéu |
| Gato | 28.788 | 16.172 | 9.796 | Quatro rodas |
| Capivara | 28.616 | 16.196 | 9.924 | Quatro rodas |
| Baú | 26.024 | 13.538 | 7.092 | Tampa |

Nas 96 comparações de repouso, a IoU mínima foi 0,999983 e o maior erro RGB médio foi 0,001293. A referência é a malha estática do mesmo nível. A pintura inicial ainda apresenta duplicação no focinho da capivara. A região do fecho do baú atravessa o corte da tampa.

Uma execução completa da prancha do baú levou 191,2 segundos e produziu um mestre de 373.196 triângulos. O ZIP forneceu três GLBs animados adicionais. O Godot 4.7.1 verificou os 15 clipes no instante de 0,5 s, incluindo ossos móveis, posições de repouso, vínculos de pele e materiais. [Relatório de geometria, pivôs e importação](images/articulation/results.json).

### Controles adicionais

| Baú sintético | Bloco de dimensões idênticas |
| --- | --- |
| ![Referência de baú](images/articulation/coffer.png) | ![Controle sem abertura](images/articulation/block.png) |

As expectativas foram gravadas antes da detecção. No baú adicional a linha estimada ficou em Y = 0,6542, ante 0,6467 esperado, diferença de 0,0075 em uma altura de 1,1. O bloco e o robô de controle ficaram para revisão. O teste utilizou oito renderizações por objeto e malhas conhecidas ou previamente reconstruídas. A amostra não estabelece uma taxa de acerto geral.

## Android emulado

![Capturas reais do visualizador no emulador](images/articulation/android.jpg)

Android 15 x86-64, WebView 124 e WebGL com aceleração da RTX 3050 do computador. A área de desenho foi de 720 × 800 pixels. A medição usa o componente ModelViewer dentro de uma página de teste com arquivos locais via ADB. Ela exclui a geração, transferência pela internet e navegação pelos formulários. Cada caso registrou 60 intervalos de requestAnimationFrame após aquecimento. A abertura inclui leitura, processamento do GLB e duas chamadas de quadro. A tabela apresenta medianas entre quatro modelos.

| Variante | Abertura, câmera fixa | FPS, câmera fixa | FPS, câmera em órbita |
| --- | ---: | ---: | ---: |
| Estático | 674 ms | 41,38 | 48,00 |
| Animado LOD 0 | 848 ms | 37,48 | 44,18 |
| Animado LOD 2 | 473 ms | 42,91 | 41,38 |

A vantagem de abertura do LOD 2 veio acompanhada de perda de nitidez nos rostos. A ordem e o movimento de câmera mudaram entre rodadas. Durante inferência concorrente em parte de uma rodada adicional, a mediana de quadros do estático caiu a 11,05 FPS. Essa rodada está preservada nos [dados brutos das três medições](images/articulation/android.json). Os resultados não permitem prever FPS em aparelhos físicos. O pacote ainda utiliza colisão estática aproximada e exige revisão antes de uso em jogo.

## Reprodução

Com os dados locais dos controles presentes, executar na raiz pelo Python do projeto, em sequência, scripts/study_articulation.py, scripts/plan_articulation.py, scripts/cut_articulation.py e scripts/study_skin.py. O diretório de trabalho é data/experiments/articulation-v1. A execução adicional com scripts/reconstruct_multiview.py usa a subpasta job-chest, o arquivo source.png do baú e request.json em modo de jogos, com 12.000 triângulos, preservação de topologia e peças animadas ativas, refinamento de cabeça desligado. scripts/articulation_control.py reserva a pasta holdout. scripts/audit_articulation.py importa os resultados no Godot e gera o pacote de validação. scripts/articulation_features.py reproduz os recortes diagnósticos.

A pasta scripts/mobile contém a aplicação de teste WebView, o manifesto e a página. A aplicação deve ser compilada como APK de teste pelo SDK Android, instalada em emulador dedicado e conectada ao servidor de loopback com adb reverse tcp:18739 tcp:18739. O comando python scripts/mobile/serve.py isolated inicia a rodada de câmera fixa antes de abrir org.formalocal.study/.Probe. scripts/mobile/compare.py combina a rodada com os registros locais anteriores de órbita e concorrência. As métricas e imagens publicadas permanecem disponíveis sem acesso aos arquivos de trabalho.
