# Reconhecimento e reconstrução de peças completas

A avaliação partiu dos [11 controles volumétricos](VOLUMES-INDEPENDENTES.md). Foram exportados 30 volumes candidatos separados em oito modelos. Os 11 conjuntos montados preservam a geometria anterior. Apenas o pescador recebeu uma correção de pintura. Os outros dez arquivos permaneceram idênticos byte a byte.

## Resultados por ilustração

| Referência | Volumes com suporte em pelo menos três vistas |
|---|---|
| Triciclo | Três rodas |
| Gato | Duas orelhas e uma roda |
| Capivara | Uma orelha, cachecol e uma roda |
| Pescador | Uma bota, chapéu e uma mão |
| Robô, rádio e baú | Nenhum volume aprovado |

![Referência, estado do modelo e volumes candidatos](images/whole-parts/ilustracoes.png)

A terceira coluna mostra as peças independentes na câmera do modelo. Cada GLB tem uma superfície fechada e conexa. Esse critério geométrico não garante que todos os detalhes ou as proporções estejam corretos. A roda da capivara permanece irregular, o chapéu apresenta deformações e partes do garfo aparecem na pintura da roda dianteira do triciclo.

## Controles sintéticos

A coruja forneceu seis volumes, a foca dois, o coelho cinco e o urso cinco. O classificador interpretou os tufos da coruja como orelhas. A troca experimental de peças destacáveis no coelho e no urso não passou pelos critérios simultâneos de silhueta, cor e profundidade. Foram preservados os conjuntos anteriores.

![Controles e volumes candidatos](images/whole-parts/controles.png)

## Procedimento

1. Grounding DINO localiza caixas a partir de vocabulário comum às 88 imagens. SAM estima as máscaras de cada instância. Uma segunda busca específica para rodas e orelhas complementa a busca geral. Há filtros heurísticos de posição, proporção e confiança que pressupõem objetos na posição vertical.
2. A reconstrução combina votação volumétrica com ajuste de superfícies arredondadas por triangulação e mínimos quadrados robustos. A alternativa para rodas usa um perfil de revolução com anéis para amostrar o cubo. As cores vêm das máscaras de referência.
3. A avaliação mede a interseção dividida pela união entre a projeção e a máscara. Cada candidato exige média de pelo menos 0,50 e três vistas com valor superior a 0,43 e evidências ainda não atribuídas. Caixas tridimensionais sobrepostas são recusadas. O uso exclusivo de evidências eliminou duas propostas duplicadas no triciclo. A mesma máscara participa da construção e da verificação. Esse índice mede consistência interna, sem estabelecer precisão semântica contra anotações humanas.
4. A integração evita sobrepor peças independentes às já presentes na malha. A troca de nós foi avaliada apenas nos dois controles sintéticos com partes destacáveis compatíveis. Os veículos ainda precisam de recorte, fechamento e ajuste de pivô.
5. O Godot 4.7.1 importou os 30 arquivos de peças e os 11 conjuntos. As verificações de animação usam as poses anteriores do gato, da capivara e do pescador. Os volumes independentes ainda não estão articulados.

## Repintura do modelo montado

A correção pontual gerou manchas apesar do erro RGB médio menor. A versão selecionada suaviza a diferença de cor apoiada por pelo menos duas câmeras, descarta regiões conflitantes e testa três intensidades. A silhueta precisa permanecer idêntica e o erro RGB médio de cada vista não pode aumentar em 384 e 640 pixels. Um controle adicional compara o erro de alta frequência a 640 pixels, com tolerância de 0,002 por vista. Ganhos médios abaixo de 0,01 unidade RGB são descartados.

No pescador, o erro RGB médio das oito vistas passou de 38,805 para 38,704 em escala de 0 a 255. A redução de 0,26% é discreta. O erro de alta frequência diminuiu nas oito vistas. As alterações atingem a textura do chapéu e da bota. A comparação amplia a região de maior mudança média local.

![Detalhe da pintura do pescador](images/whole-parts/pintura.png)

## Reprodução local

A bateria usa o ambiente CUDA com os pesos locais de Grounding DINO Tiny e SAM ViT Base, as referências anteriores, os resultados de volume-parts-verified e o projeto Godot de parts-finish-v1.

```powershell
.venv\Scripts\python.exe scripts/detect_whole_parts.py
.venv\Scripts\python.exe scripts/fit_whole_parts.py
.venv\Scripts\python.exe scripts/paint_whole_parts.py
.venv\Scripts\python.exe scripts/check_whole_swap.py
.venv\Scripts\python.exe scripts/report_whole_parts.py
godot_console --headless --path data/experiments/parts-finish-v1 --script (Resolve-Path scripts/check_volumes_v2.gd).Path -- (Resolve-Path data/experiments/whole-parts-v1).Path (Resolve-Path data/experiments/volume-parts-verified).Path
```

O pacote local `data/experiments/whole-parts-v1/modelos.zip` reúne os modelos montados, as peças candidatas e as métricas. Os rótulos em inglês são hipóteses do detector. O gerador da interface permanece independente do estudo.
