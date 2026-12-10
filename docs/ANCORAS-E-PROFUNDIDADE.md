# Âncoras de superfície e profundidade local

## O que foi feito

Implementada análise de correspondências entre os traços observados na frente
e nas vistas frontais em 3/4. As câmeras ficam fixas. O ajuste procura um ponto
num triângulo visível da superfície usando coordenadas baricêntricas e mede
seu erro de projeção em cada imagem. Também triangula um ponto livre para
distinguir incompatibilidade entre desenhos/câmeras de incompatibilidade com
a superfície existente.

A análise integrada é somente diagnóstica: não deforma automaticamente a malha.
Testes de deformação foram feitos em variantes separadas e preservadas.

## Primeira medição

Fonte: `079afa48-dfc5-494c-9306-45d262f4edee`. Sem editar a geometria:

| Traço | Erro frontal do ponto na superfície | Erro no recorte local em 3/4 |
| --- | --- | --- |
| Olho correspondente a `front_left` | 9,33 px | 29,35 px |
| Olho correspondente a `front_right` | 14,11 px | 31,10 px |

As imagens locais são recortes ampliados; seus pixels não são diretamente
comparáveis aos pixels da imagem completa. O ajuste usa erros normalizados
pela diagonal da região da cabeça na frente e do recorte local em 3/4.

Os pontos triangulados livres ficam afastados da superfície em aproximadamente
7,7% e 9,1% da maior dimensão da região de cabeça analisada. Seus erros de
projeção são menores: aproximadamente 3,0/7,9 px e 3,7/9,6 px nas respectivas
imagens frontal/local. Isso sugere uma discrepância de profundidade e/ou
calibração local; não comprova que a triangulação seja a anatomia correta.

Testadas as duas associações possíveis dos olhos. A associação de menor custo
é mantida para análise, com verificação da separação entre os custos. Só existem
duas observações por olho; ainda não é uma reconstrução semântica geral.

O centro da caixa do focinho também foi medido, mas é dependente da vista.
Por isso ele não foi usado como um alvo de deformação. Nos experimentos ele
serviu como controle imóvel.

Evidências: `data/experiments/surface-anchors-v1/anchors.json` e
`anchor-reprojection.png`. Verde marca o observado; rosa marca a projeção do
ponto ajustado à superfície.

## Deformação por controles: reprovada

`anchor-depth-v1` testou um campo gaussiano guiado pelos dois olhos, com limite
de deslocamento e região protegida. O ajuste teve pouco ganho e inverteu
centenas de faces. Não foi incorporado ao gerador.

O teste inicial também contava faces degeneradas já existentes como falhas
novas, inclusive no controle de intensidade zero. A avaliação foi corrigida
para separar degeneração preexistente de reversão/colapso novo. Os relatórios
iniciais foram preservados; a reavaliação geométrica está em
`data/experiments/anchor-depth-v1/validated-geometry.json`.

Os erros normalizados da primeira tentativa usavam escala fixa de imagem,
enquanto a comparação seguinte usa a escala da região. Não comparar seus
valores diretamente. A primeira tentativa foi rejeitada pela geometria,
independentemente do valor de erro de projeção.

## Ajuste suave de profundidade

`anchor-depth-v2` testa um único deslocamento em profundidade Y nas coordenadas
originais Z-up, ponderado por uma gaussiana em XY e por uma faixa suave de
altura. Fora dessa faixa, os vértices ficam exatamente fixos. X e Z não mudam.
As câmeras globais e locais, o orçamento e a resolução de textura são os mesmos.
As dimensões e o transform de normalização do asset foram conferidos.

| Intensidade relativa à região | Erro médio normalizado das âncoras | Maior perda de IoU nas oito vistas | Novas faces invertidas |
| --- | --- | --- | --- |
| 0, controle | 0,060314 | 0 | 0 |
| 0,01 | 0,057715 | 0,000580 | 0 |
| 0,025 | 0,054315 | 0,001506 | 0 |
| 0,04 | 0,050634 | 0,002360 | 0 |

Na maior intensidade, o erro médio caiu **16,05%**. A maior perda de coincidência
da silhueta foi de aproximadamente **0,236 ponto percentual**. O deslocamento
máximo da reconstrução, para o asset de 2 m, foi de **4,23 cm**. Não houve novas
faces invertidas ou colapsadas, nem mudança de conectividade da reconstrução.
Existiam três faces degeneradas na fonte, registradas separadamente.

Controle: `1dbde955-c97e-4d55-97f2-342f33b089c6`.
Variantes: `f9c16b47-b819-4ab0-a5fd-9aff4fe4d178`,
`71304ba4-7e3d-4bc6-8d62-af812e6d13e4` e
`380e9ee4-8c97-45f0-9cdc-e33dc15d1f70`.

**Esperado:** aproximar a profundidade das correspondências sem distorcer a
cabeça ou alterar o restante do veículo.

**Observado:** a discrepância medida diminuiu com a intensidade e a superfície
permaneceu geometricamente estável nos testes. Ainda existem olhos duplicados,
costuras e defeitos da fruta/orelhas/lenço. Um olho continua acima do limite
experimental de erro normalizado de 5%. O ganho numérico não se traduz em
correção visual suficiente para adoção automática.

**Decisão:** preservar a variante como experimento 3D e manter a deformação
automática desligada. As oito vistas são diagnósticos usados no experimento,
não uma validação independente. Duas vistas em 3/4 já forneceram informações
para as âncoras; nenhuma dessas métricas comprova fidelidade 3D verdadeira.

Evidências em `data/experiments/anchor-depth-v2/`: `results.json`,
`decision.json`, `geometry-color-comparison.png` e `oblique-comparison.png`.
O JSON da comparação em 3/4 declara explicitamente que a geometria mudou.
Os GLBs mantêm 8.000 / 4.000 / 2.000 triângulos e colisão separada.

## Acompanhamento integrado ao gerador

Com a opção regional do rosto ativada e candidatos confiáveis disponíveis,
o pipeline calcula correspondências e publica a prévia **Traços e superfície**.
Verde é o traço observado; rosa é a projeção do ponto ajustado à malha.
O relatório acompanha a geração, o pacote e a tela de resultado. A interface
informa quando as referências ainda discordam da superfície e não aplica
deformação automaticamente.

Teste completo: `eb5388d5-851f-4abe-8443-8a6890a28a4e`, pipeline de **167,7 s**
com pico CUDA de **2.514 MiB**. O limite das âncoras não foi satisfeito, e a
geometria foi preservada. Prévia, JSON, URLs e ZIP foram conferidos. A interface
foi validada no navegador; o experimento de profundidade também foi aberto e
explorado na mesma tela, sem erros de console no percurso observado.

Godot importou os três LODs e a colisão de 124 triângulos, tanto da geração
com diagnóstico quanto da variante de profundidade de maior intensidade.
O tempo do experimento em cache é reexportação, sem nova inferência neural.

31 testes automatizados passaram. Os novos casos verificam recuperação de
uma âncora conhecida, rejeição de correspondências conflitantes, limites de
deformação, preservação de vértices protegidos e distinção entre faces
degeneradas preexistentes e falhas novas. Sintaxe JS e compilação dos novos
módulos Python também foram conferidas.

## Reprodução

```powershell
.\.venv\Scripts\python.exe scripts/analyze_surface_anchors.py 079afa48-dfc5-494c-9306-45d262f4edee --output data/experiments/surface-anchors-v1
.\.venv\Scripts\python.exe scripts/experiment_anchor_depth.py 079afa48-dfc5-494c-9306-45d262f4edee --anchors data/experiments/surface-anchors-v1/anchors.json --output data/experiments/anchor-depth-v2 --method smooth
```

Os scripts geram novas identificações para preservar as variantes anteriores.
Próximos testes: correspondências com uma terceira observação confiável por
olho, separação do erro de câmera do erro de superfície e ajuste conjunto da
aparência por região. Não aumentar a intensidade somente para reduzir um número.
Animação permanece fora deste ciclo.
