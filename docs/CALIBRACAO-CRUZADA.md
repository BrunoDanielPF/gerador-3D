# Calibração cruzada de contornos e traços

## Plano e escopo executado

Primeira etapa do plano de posições → profundidade por peça → pintura por
elemento. Implementar e testar o ajuste conjunto do enquadramento de cinco
vistas da cabeça. A etapa de pintura continua pendente: este ciclo não muda
cores nem afirma que o vazamento do estepe foi corrigido.

1. Acrescentar narinas aos olhos, usando componentes escuros compactos abaixo
   dos olhos confirmados. Contagens ambíguas impedem o uso do traço.
2. Ajustar conjuntamente os pontos 3D livres e o enquadramento das vistas,
   mantendo a frente fixa para impedir que todo o conjunto se desloque.
3. Restringir cada vista a 12 pixels de translação e 3% de escala. Comparar
   contornos nos dois sentidos; normalizar os resíduos dos traços pelo tamanho
   da região observada, pois os recortes locais têm uma escala diferente.
4. Treinar com olhos e verificar narinas; repetir treinando com narinas e
   verificando olhos. Os traços reservados não entram no otimizador.
5. Registrar candidatos, contornos, métricas e motivos de recusa no loading e
   no relatório. Não substituir as câmeras da pintura automaticamente.

Este ajuste é uma correção limitada do enquadramento no plano da imagem.
Não estima novos ângulos de câmera e não recupera profundidade. Contornos
são restrições por vista, não correspondências de pontos 3D entre desenhos.

## Experimentos e correções do método

`data/experiments/joint-calibration-v1` usou a máscara SAM do crânio como
contorno de referência. O recorte 3D estabelecido também inclui orelhas,
acessórios e pescoço. Essa comparação entre regiões diferentes produziu
IoUs de apenas 0,41–0,53: uma melhora do número poderia encolher a cabeça
indevidamente. A estratégia foi descartada.

A versão atual usa o contrato do recorte local já estabelecido. Para vistas
globais, o alpha é limitado pela caixa expandida da cabeça. Isso melhora a
comparabilidade, mas os limites das caixas continuam aproximados; não são
segmentações exatas das peças. Os contornos das vistas locais também incluem
os acessórios presentes nos recortes.

Um teste com silhuetas idênticas encontrou uma tendência artificial a
encolher por frações de pixel: os pontos de contorno do OpenCV estavam dentro
da máscara e a distância assinada lhes atribuía -1. Corrigimos o campo para
que a fronteira interna tenha distância zero. Também exigimos ganho absoluto
de pelo menos 0,5 pixel para não aprovar ruído numérico como evolução.

## Resultado controlado

Fonte: `dbb9145b-a266-474e-9a1d-83337cf9e2a3`, mesma geometria, imagens e câmeras
do teste anterior. Evidências: `data/experiments/joint-calibration-v4/`.

Foram encontrados dois olhos e duas narinas frontais; um olho e duas narinas
em cada oblíqua; um olho e uma narina em cada lateral. Isso fornece quatro
hipóteses de traços, cada uma com três observações. A identidade das narinas
usa a ordem horizontal dos desenhos e a hipótese do lado visível; não é uma
identidade semântica comprovada. A validação cruzada pode recusá-la.

| Verificação não usada no ajuste | Erro médio anterior | Erro candidato | Redução |
| --- | ---: | ---: | ---: |
| Narinas, treinando com olhos | 22,63 px | 19,20 px | 15,14% |
| Olhos, treinando com narinas | 27,16 px | 25,05 px | 7,76% |

Os números são médias das previsões de observações omitidas, feitas com as
outras duas vistas. Pixels de recortes de escalas diferentes não representam
uma unidade física comum; a aprovação também usa o erro normalizado pela
diagonal da região. Não são medidas de precisão 3D real.

No candidato treinado com olhos, a IoU lateral esquerda passou de 0,7972
para 0,8519; a direita, de 0,7799 para 0,8453. As oblíquas se mantiveram
próximas de 0,862 e 0,849. Melhor sobreposição de contornos não garante que
os detalhes internos estejam no lugar correto.

**Candidato recusado:** o maior erro normalizado ficou próximo de 10%, acima
dos 5% exigidos, e as escalas laterais chegaram ao limite permitido. Ambas
as rodadas precisam passar. A geometria e a pintura do resultado são
preservadas, inclusive quando um candidato passa as verificações numéricas.

## Verificação

44 testes passaram, com um aviso de depreciação já existente no Starlette.
Os testes novos verificam a transformação dos pixels, rejeição da boca como
narina, ausência de contaminação pelos traços reservados, recuperação de um
erro sintético conhecido, recusa de entradas inválidas e ausência de falsa
aprovação de vistas que já coincidem. A checagem JavaScript também passou.

A primeira geração completa (`13a0c4df-e841-4143-8c8a-5e6c396ee625`) foi
excluída da comparação: um bloqueio temporário de `progress.json` no Windows
interrompeu o callback da segmentação e acionou o fallback por caixas. O
jornal de progresso agora usa nomes temporários únicos e tenta novamente
quando encontra esse bloqueio. Uma falha persistente na prévia é registrada
no log e não desativa o processamento; o próximo evento tenta publicar
novamente. Dois testes simulam o bloqueio temporário e a recuperação depois
de um bloqueio persistente. Outros erros de armazenamento continuam visíveis.

O relatório `joint-calibration.json` e a figura `joint-calibration.png` são
incluídos na análise regional da geração. O visualizador mostra quatro
traços e oferece o relatório; a galeria de etapas explica as cores.

Integração validada: `58586698-fe2e-4c0a-8507-299597fc7e84`, 83,3 segundos
reaproveitando o volume neural de controle. A segmentação e a análise passaram
pelo fluxo real, sem fallback. O volume neural ficou exatamente igual. A
textura recalculada apresentou diferenças mínimas de arredondamento: erro
médio de 0,000000486 na escala 0–1 e 0,019% dos pixels diferentes. Não é uma
nova técnica de pintura nem uma melhora visual comprovada. O ajuste candidato
continua sem aplicação.

Godot importou os três LODs de 8.000 / 4.000 / 2.000 triângulos e a colisão
de 124 triângulos. O ZIP contém ambos os novos artefatos e passou na
verificação de integridade. A galeria e o resumo foram conferidos no
navegador, com o modelo em rotação e sem erros de console.
Evidências: `data/experiments/joint-calibration-integration/result.json`.

Para repetir o refinamento completo sem recalcular o volume neural:

```powershell
.\.venv\Scripts\python.exe scripts/refine_turnaround_cached.py dbb9145b-a266-474e-9a1d-83337cf9e2a3 --output data/experiments/joint-calibration-integration
```

O validador Godot deve ser executado com `--path data/godot-validation` e o
caminho absoluto de `scripts/verify_godot.gd`; fora do projeto de validação,
esta instalação do Godot encerrou por falha interna ao importar o arquivo.

## Próxima evolução exigida pelos resultados

O ajuste de posição e escala, sozinho, não resolveu o desacordo. O próximo
experimento deve separar erro angular de câmera, inconsistência do desenho
e erro de forma: variar os ângulos de maneira limitada, validar os contornos
renderizados novamente e testar os mesmos traços reservados. Depois disso,
refinar a profundidade com identidades de peças preservadas nos LODs. Só
então aplicar a pintura por elemento, usando o estepe nos três ângulos como
caso obrigatório de regressão.

Reprodução sem nova inferência neural:

```powershell
.\.venv\Scripts\python.exe scripts/analyze_feature_tracks.py dbb9145b-a266-474e-9a1d-83337cf9e2a3 --output data/experiments/joint-calibration-v4
```
