# Segmentação da superfície por material

![Antes, máscaras e texturas dos GLBs principais](images/surface/compare.png)

A coluna central destaca as áreas selecionadas. O pescador aparece de frente e de costas. As duas linhas seguintes mostram o gato e a capivara. Os tons das máscaras são ilustrativos e ficam fora da textura final.

## Critérios

A opção experimental **Refinar cabeça, roupas e acessórios** usa as observações multivista e os traços da referência frontal para localizar a cabeça e exigir dois olhos visíveis. A posição 3D e a orientação de cada ponto da textura restringem a seleção. A mesma paleta de referência orienta os três níveis de jogo.

- **Olhos** usam os traços escuros ao redor do par confirmado. Uma alternativa por simetria exige pigmento escuro na vizinhança e no ponto correspondente do outro olho.
- **Pele ou pelagem** usa amostras das bochechas. As regiões dos olhos e do focinho animal são protegidas.
- **Focinho** usa a região central abaixo dos olhos. A presença de bigodes restringe a extensão vertical.
- **Cabelo** usa uma área escura sob o chapéu vista de costas. Uma sombra ainda pode confundir a seleção.
- **Roupa** usa a família de cores predominante na região indicada pelo detector junto ao pescoço. A máscara pode incluir partes da gola. Nos animais a seleção privilegia a face frontal do lenço.

Cada área fornece três subconjuntos intercalados de pixels para ajuste, seleção e veto. A correção de tom compete com a de contraste e, para olhos, com uma reparação por simetria. A mudança aceita exige queda superior a 7% no erro de seleção, melhoria no ajuste e ausência de piora no veto. O limite é de dez unidades por canal. A faixa de amostragem dos cortes UV permanece protegida.

## Resultados

O erro de paleta é a média das diferenças absolutas entre os percentis 20, 50 e 80 de cada canal RGB da região e da referência, na escala de 0 a 255. Mede a distribuição das cores. Contornos, posição e duplicação exigem avaliação espacial separada.

| GLB principal | Olhos | Pele ou pelo | Focinho | Cabelo | Roupa |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pescador | 6,51 → 4,93 | 10,50 → 4,61 | — | 1,78 → 1,11 | 5,67 → 1,56 |
| Gato | 11,47 → 6,02 | 3,27 → 2,71 | 21,16 → 13,92 | — | 2,18 → 0,62 |
| Capivara | 10,32 → 5,48 | 3,67 → 0,78 | 1,91 → 1,02 | — | 1,78 → 1,44 |

A tabela usa o subconjunto de veto, que participa da decisão. Na verificação adicional, as cores dos olhos foram comparadas às dos dois perfis originais do gato e da capivara. As cores laterais ficaram fora do ajuste, embora os perfis participem da identificação dos olhos. O erro médio caiu de **9,47 para 5,79** nas 12 comparações, com queda em todas.

Nos nove GLBs de personagens, 33 regiões receberam ajuste de tom e duas receberam ajuste de contraste. O lenço da capivara no nível mais leve manteve a pintura. A alternativa por simetria funcionou em uma lacuna sintética e não venceu nos modelos reais. O focinho do gato ainda apresenta o maior desvio de paleta.

Os três GLBs do baú conservaram seus hashes. A verificação dos arquivos reabertos confirmou posições e faces idênticas, UVs dentro de tolerância e ausência de aumento da média e do percentil 95 das emendas avaliadas. A exportação integrada do pescador confirmou igualdade entre os PNGs e as texturas incorporadas. O Godot 4.7.1 carregou as 12 cenas com os componentes esperados.

## Reprodução

A execução utiliza os modelos locais do [estudo de materiais](MATERIAIS.md) e as oito referências de cada entrada.

~~~powershell
.venv\Scripts\python.exe scripts/study_surface.py
.venv\Scripts\python.exe scripts/report_surface.py
.venv\Scripts\python.exe scripts/verify_region_delivery.py --muzzle --parts --portrait --zones --materials --surface
~~~

Os resultados ficam em data/experiments/surface-v1/report.json e profiles.json. O projeto game desse diretório permite executar check_component_scenes.gd e render_components.gd.

![Resultados atuais no Godot](images/surface/godot.jpg)
