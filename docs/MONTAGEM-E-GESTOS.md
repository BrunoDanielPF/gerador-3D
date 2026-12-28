# Montagem e articulação em oito vistas

O conjunto usa os 11 [modelos da avaliação de rodas](RODAS-TRICICLO.md). O triciclo recebeu uma nova estrutura superior. O coelho e o urso receberam articulações, com a geometria em repouso preservada. Os outros oito GLBs permaneceram idênticos byte a byte.

## Triciclo de carga

O perfil experimental representa caixa, tampa, bolsa, banco e guidão com formas ajustáveis. A busca usa as silhuetas e a diferença de cor nas oito câmeras. A pintura deriva das cores predominantes nas referências. A amostragem por faixas na caixa evita copiar o guidão e o fundo para a tampa. O modelo mantém os três pivôs e o clipe de rotação.

| Resolução | Pixels divergentes antes | Depois | Erro RGB antes | Depois |
|---|---:|---:|---:|---:|
| 384 × 384 | 5.560,50 | 5.341,75 | 37,97 | 29,75 |
| 640 × 640 | 15.326,50 | 14.780,13 | 38,07 | 30,18 |

Cada valor representa a média das oito vistas. A divergência da silhueta é o número de pixels que pertencem a apenas uma das duas máscaras. O erro RGB é a diferença absoluta média por canal no interior da referência, em escala de 0 a 255. O GLB reaberto apresentou redução de 3,56% no erro de silhueta e 20,73% no erro RGB a 640 pixels. Houve redução em cada vista e nas duas resoluções.

![Triciclo em quatro vistas](images/cargo/triciclo0.png)
![Demais vistas do triciclo](images/cargo/triciclo1.png)

![Clipe Roll com marcadores exclusivos da inspeção](images/cargo/giro.gif)

A união das partes fixas forma um conjunto conectado. A verificação de interseções testou 13 ângulos por roda. O Godot 4.7.1 verificou as três rodas em 33 instantes. O perfil usa proporções e materiais específicos desse tipo de triciclo em coordenadas normalizadas. Ainda há diferenças no tamanho do guidão, nas faixas da tampa e na inclinação do quadro. As vistas de ajuste também são as vistas de avaliação.

## Dois pares de rodas

A associação das máscaras usa seis vistas laterais e oblíquas. O ajuste estima dois eixos simétricos, altura de contato e raio compartilhados. O teste recuperou as estampas dos cubos usando amostras das laterais. A terceira coluna mostra as peças isoladas.

![Candidatos de quatro rodas](images/cargo/eixos.png)

| Controle | Pixels divergentes antes → teste | Erro RGB antes → teste | Resultado |
|---|---:|---:|---|
| Gato | 11.431 → 11.341 | 51,24 → 51,82 | Original preservado |
| Capivara | 10.815 → 10.638 | 40,92 → 41,25 | Original preservado |

O ensaio de recorte usa a carroceria anterior à adição dos volumes independentes e uma cor provisória na cavidade. A variação medida inclui esses fatores. A textura e o contato nas bordas dos para-lamas exigem validação antes da troca definitiva. Os arquivos de eixos ficam separados do pacote principal.

## Cabeça e orelhas

O clipe `Look` de dois segundos usa um pivô no pescoço e dois nas bases das orelhas. Olhos, nariz e focinho acompanham a cabeça. O algoritmo requer nós faciais separados. O pescador continua com a animação original, pois os braços permanecem unidos ao corpo.

![Gestos do coelho e do urso](images/cargo/gestos.gif)

A conferência compara os vértices e as transformações em repouso antes e depois da exportação. O Godot importou os 11 arquivos e validou 33 poses por personagem, incluindo retorno ao repouso, posição relativa dos traços faciais e movimento das orelhas.

## Articulação do pescoço

O estudo separado `look-v1` acrescenta um giro de ±6° ao clipe `Motion`. O pivô usa as posições das orelhas. Os pesos variam gradualmente no pescoço e consideram a profundidade e a conexão entre triângulos. O chapéu, as orelhas e os demais acessórios faciais mantêm os movimentos locais. A vara fica fora da região móvel. As rodas e os braços permanecem estáticos.

O Godot 4.7.1 reproduziu 33 poses de cada GLB original e articulado. A renderização local aplica as transformações dos ossos lidas do Godot aos vértices e pesos dos GLBs. Os GIFs mostram um recorte frontal fixo com paleta compartilhada entre quadros.

| Modelo | Pixels acima da tolerância em repouso em duas execuções | Maior variação de comprimento de uma aresta durante o gesto |
|---|---:|---:|
| [Capivara](images/cargo/capivara.gif) | 0 a 3 | 14,39 mm |
| [Gato](images/cargo/gato.gif) | 0 | 12,60 mm |
| [Pescador](images/cargo/pescador.gif) | 3 a 4 | 4,15 mm |

A geometria retorna ao repouso nos três modelos. Após a renderização e conversão para GIF, o primeiro e o último quadro coincidem no gato e no pescador. Na capivara, 29 dos 380.160 pixels diferem entre esses quadros.

A comparação em repouso usa oito vistas de 384 × 384 por modelo, antes da conversão para GIF. Conta pixels com diferença superior a 1/255 em algum canal RGBA. As faces e coordenadas UV da malha texturizada são iguais. Os vértices retornam à posição original com tolerância absoluta de 0,000001 m. A variação das arestas mede a deformação da malha texturizada na escala de 2 m. A avaliação não garante ausência de interseções durante o movimento ou fidelidade da pintura nas regiões ocultas.

## Passageiro e rodas

No modo de jogos multivista, a opção **Animar a cabeça do passageiro** depende de **Preparar peças animadas**. O reconhecimento de quatro rodas habilita a busca do passageiro. A posição do pescoço usa as caixas superiores detectadas nas vistas frontal, lateral esquerda e lateral direita. A altura da base e a profundidade estimada precisam ser compatíveis. O peso da articulação varia com a distância ao eixo e a altura. O osso `BonePassenger` gira até 5° para cada lado. A parte inferior permanece fixa em relação à carroceria. A cabeça continua ligada à malha por deformação suave.

O procedimento exige suporte geométrico e limita a variação do comprimento das arestas nos extremos do gesto. Se algum nível falhar, o pacote mantém apenas o movimento das rodas nos três níveis. A opção começa desativada. O baú e o pescador seguem os respectivos planos de articulação.

| Controle | Níveis | Corpos de colisão por cena | Movimento conferido |
|---|---:|---:|---|
| [Gato](images/cargo/gato-rodas.gif) | 3 | 6 | Cabeça e quatro rodas |
| [Capivara](images/cargo/capivara-rodas.gif) | 3 | 6 | Cabeça e quatro rodas |
| Pescador | 3 | 10 | Cabeça e membros |
| Baú | 3 | 2 | Tampa |

O teste reutilizou as malhas estáticas e observações do estudo de emendas. As coordenadas dos vértices, os atributos UV e as curvas de rotação anteriores foram comparados com os GLBs animados de controle. O Godot 4.7.1 verificou 33 poses por clipe nos 12 arquivos extraídos dos pacotes. A rotação das rodas foi conferida com tolerância de 0,001° e a da cabeça com 0,1° devido à reamostragem da curva na importação. Uma segunda importação das cenas verificou os colisores no repouso e em 0,5 s. Os GIFs usam as transformações lidas do Godot e a textura do nível principal.

As irregularidades da geometria original dos pneus continuam visíveis durante o giro. Os testes não medem a aderência ao solo ou a dinâmica de suspensão.

Para reproduzir a validação após a [reexportação das quatro referências](QUALIDADE-PACOTE.md), executar no ambiente local com Godot disponível.

```powershell
.venv\Scripts\python.exe scripts/check_passenger.py
godot_console --headless --path data/experiments/parts-finish-v1 --script (Resolve-Path scripts/check_package_motion.gd).Path -- (Resolve-Path data/experiments/passenger-v1).Path cat capy chest fisher
.venv\Scripts\python.exe scripts/report_passenger.py
.venv\Scripts\python.exe scripts/import_passenger.py
```

## Reprodução

A rotina usa o ambiente 3D, os resultados locais das etapas anteriores e o Godot. A execução ocorre fora do navegador.

```powershell
.venv\Scripts\python.exe scripts/study_cargo.py
.venv\Scripts\python.exe scripts/report_cargo.py
godot_console --headless --path data/experiments/parts-finish-v1 --script (Resolve-Path scripts/check_wheel_swap.gd).Path -- (Resolve-Path data/experiments/cargo-v1).Path
.venv\Scripts\python.exe scripts/study_look.py
godot_console --headless --path data/experiments/parts-finish-v1 --script (Resolve-Path scripts/check_look.gd).Path -- (Resolve-Path data/experiments/look-v1).Path
.venv\Scripts\python.exe scripts/report_look.py
```

Em `data/experiments/cargo-v1`, o arquivo `modelos.zip` reúne os 11 GLBs selecionados e seus relatórios. Os candidatos ficam em `cat/axles.glb` e `capy/axles.glb`.
