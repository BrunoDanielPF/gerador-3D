# Nitidez, profundidade e processo visível

## Escopo deste ciclo

Continuamos com malha estática para Godot. Rodas animáveis, pivôs e movimento
do personagem ficam para uma etapa futura. O objetivo atual é preservar a
identidade e os detalhes do objeto em vários ângulos e explicar o processamento
com evidência real.

## Teste controlado de orçamento

Entrada: a prancha revisada de oito posições, reconstrução neural em cache do
modelo `97336af1-9755-4598-8680-4e93b1bea33f`. Mesma fonte, câmeras globais,
calibração local da cabeça e ajuste de rodas. Mudamos um fator de cada vez.
Os tempos abaixo são apenas reexportação em cache, sem nova inferência.

| Malha / textura | GLB principal | Reexportação | Identificador |
| --- | --- | --- | --- |
| 8.000 / 1.024 px | 1.163.752 bytes | 11,5 s | `c33f662a-8535-4b54-8346-7de1362a63bd` |
| 8.000 / 2.048 px | 2.808.476 bytes | 20,3 s | `6559dea6-93f2-4653-adcf-48eded5c947a` |
| 16.000 / 2.048 px | 3.126.224 bytes | 21,4 s | `bffb3fcc-b988-4c87-82e8-80a0a52b04e7` |

**Esperado:** aumentar a textura deve preservar melhor as bordas dos desenhos;
aumentar a malha deve preservar relevos já presentes na reconstrução densa.

**Observado:** o gradiente médio no recorte frontal da cabeça passou de 0,2970
para 0,3053 com a textura maior (cerca de 2,8%). É um indicador de energia de
bordas, não uma medida de qualidade perceptiva. A geometria das duas variantes
de 8.000 é idêntica. A silhueta frontal permaneceu com IoU 0,9466.

A variante de 16.000 chegou a IoU frontal 0,9478, enquanto uma das laterais
caiu ligeiramente de 0,9410 para 0,9407. Preservou pequenos relevos, mas os
defeitos da fruta, orelhas, lenço e costuras continuam. A malha sem textura
ajuda a distinguir relevo de detalhe desenhado. Esses números medem concordância
2D com desenhos de entrada, sem comprovar profundidade 3D verdadeira.

**Decisão:** manter 1.024 como padrão equilibrado e 2.048 como opção de detalhe.
Não dobrar automaticamente a malha. Um aumento de orçamento não substitui
correção da superfície e correspondência entre regiões.

Arquivos: `data/experiments/detail-budget/results.json`, `head-comparison.png`
e `full-comparison.png`. Reprodução:

```powershell
.\.venv\Scripts\python.exe scripts/experiment_detail_budget.py 97336af1-9755-4598-8680-4e93b1bea33f
```

## Experimento conservador de costuras

O amostrador pode misturar apenas observações cuja diferença máxima por canal
seja menor que 0,10 e cujo peso seja pelo menos 20% do dominante. Conflitos
mantêm a projeção dominante. A opção não está ativada na geração normal.

Na variante experimental, apenas 0,283% das amostras da textura principal
entraram na mistura. Isso limita o possível ganho e não resolve os olhos
duplicados ou deformações da cabeça. O teste automatizado verifica que duas
cores próximas são misturadas e que características incompatíveis não são
combinadas.

Uma primeira comparação por reabertura do GLB apresentou diferenças além da
mistura, apesar de manter os vértices. A passagem novamente por normais/UVs e
amostragem não é equivalente ao exportador original. Por isso o controle
precisa passar pela mesma reexportação e manter também a calibração da cabeça.
Não usar essa primeira comparação para atribuir todo o efeito à mistura.

O controle repetido pelo mesmo caminho (`70d3cff4-5791-4511-b75b-87bb2ef0abb2`)
foi comparado com a variante de mistura (`a7d04eff-8091-4e01-964e-a3dc8c35c67d`).
As câmeras globais e locais e a geometria são as mesmas. Somente 0,206% dos pixels
do atlas mudaram, com diferença média por canal de 0,0054 em escala 0–255.
Na comparação visual o ganho é quase imperceptível. Mantemos a opção restrita
ao script experimental, sem ativá-la no fluxo normal. Evidência:
`compatible-blending-controlled.png` e `compatible-blending-controlled-metrics.json`
na pasta do experimento.

## Acompanhamento implementado

O modo prancha registra eventos persistentes e anuncia uma prévia somente
depois que seu arquivo existe. O navegador acompanha:

1. Recortes reais e separação do fundo.
2. Contorno do objeto, bordas da imagem e paleta observada.
3. Malha inicial sem textura, explorável em 3D.
4. Profundidade relativa calculada da malha estimada.
5. Alinhamento e hipóteses de partes detectadas.
6. Primeiro LOD com textura, seguido dos demais níveis.
7. Colisão, pacote e resultado final.

Contornos e paleta são visualizações auxiliares dos dados; não são novos
condicionamentos do modelo neural. O mapa de profundidade deriva da geometria
estimada, sem medição física da imagem. Os eventos são reais; a barra indica
marcos aproximados do fluxo, não uma contagem exata de operações de inferência.
Durante a inferência ainda não existe uma malha intermediária disponível:
mostramos os dados preparados até a extração terminar.

O histórico permanece disponível após a conclusão e acompanha o ZIP com as
prévias. O loading detalhado está integrado ao modo prancha; os motores de
imagem única continuam com a barra anterior.

Teste completo `6c156441-4d0f-49a0-a95b-41b39c97060a`: 191,5 s de pipeline,
2.514 MiB de pico CUDA; histórico de ponta a ponta aproximadamente 195,8 s
incluindo inicialização. Volume inicial disponível aos 145,5 s; primeiro LOD
texturizado aos 186,6 s. API, URLs das prévias, ZIP e importação Godot dos
8.000 / 4.000 / 2.000 triângulos e colisão de 124 triângulos foram conferidos.
Navegação validada durante a geração e no histórico concluído, sem erros de
console no percurso observado. Testes automatizados: 23 passaram.

## Próximos ciclos, em ordem de impacto esperado

| Etapa planejada | Problema tratado | Mudança esperada | Como decidir |
| --- | --- | --- | --- |
| Máscaras por região e correspondências de características | Caixas amplas incluem orelha, fruta, lenço e cabeça ao mesmo tempo | Alinhar olhos, focinho, orelhas e acessórios com menos transferência indevida | Comparar recortes em câmeras fixas e vistas em 3/4; preservar o original se a confiança for insuficiente |
| Refinamento local da superfície | Mais triângulos preservam inclusive deformações | Ajustar pequenas regiões usando contornos de várias vistas, com limites de deslocamento e regularização | Conferir também as quatro vistas em 3/4 que não condicionaram a forma, a malha sem textura e a integridade das rodas |
| Redução com prioridade de detalhe | Redução uniforme perde relevos importantes | Concentrar o orçamento nas silhuetas e peças pequenas antes de aumentar o total | Comparar 3.000 e 8.000 triângulos no mesmo conjunto de câmeras e no Godot |
| Aparência por região e confiança | Topo e transições ainda recebem projeções inadequadas | Preservar desenhos em uma projeção coerente e tratar áreas sem referência separadamente | Medir cobertura, registrar mudanças e revisar as transições em 360° |
| Referências de áreas ocultas | A prancha atual não observa diretamente o topo | Testar entrada opcional de topo/base sem inventar evidência | Só considerar melhoria quando o modelo permanecer coerente nas outras vistas |

Essas etapas ainda não foram implementadas neste ciclo. Para animação futura,
será necessário separar as peças, definir pivôs/eixos das rodas e preparar a
estrutura do personagem; não adicionamos rig ou movimento agora.
