# Regressão de pintura: referências 3/4

O teste preserva a malha, UV, materiais e câmeras de origem. Os PNGs reservados foram usados apenas para avaliar GLBs; a repintura utiliza os recortes já presentes na prancha. Sem nova inferência neural e sem alteração dos pacotes de controle.

No triciclo, as duas laterais tiveram sobreposição de silhueta de aproximadamente 46% no alinhamento de origem e foram rejeitadas. Aproximadamente 59,4% das amostras ocupadas na textura receberam o marrom padrão sem cor observada. Dos pontos anteriormente sem pintura o teste das duas diagonais frontais adicionou amostras a 843.325 de 2.106.858 texels, sem tocar nos pixels originalmente sustentados. As diagonais traseiras foram recusadas (74,5% e 73,4%, abaixo do limite experimental de 75%). Raios sozinhos não recuperam observações ausentes.

| Caso | Erro de cor mediano original | Com raios | Lacunas preenchidas pelas diagonais |
| --- | ---: | ---: | ---: |
| Rádio | 13,9% | 14,0% | 13,4% |
| Triciclo | 22,1% | 22,3% | 18,7% |
| Robô | 15,3% | 15,4% | 14,6% |

Silhueta e área comparada idênticas em todas as vistas. No triciclo, o erro médio nos pixels da cor azul estrutural do gabarito caiu de 21,2% para 18,0%, na mesma área compartilhada. Ainda há riscos de pintura errada perto de peças finas e áreas sem observação: **nenhum caso atingiu o alvo de 10% de erro mediano**, portanto o método fica experimental. As poses iniciais das diagonais correspondem ao template sintético desta rodada, não a uma regra universal de relabelagem. Nova avaliação cega precisa de uma prancha ainda não usada.

## Onde se perdeu a forma do triciclo?

Na mesma avaliação, o volume denso já tinha 73,66% de sobreposição mediana. Principal/LOD1/LOD2: 73,54%/73,44%/73,31%. A redução pouco explica o desvio total deste caso; aumentar a contagem dos LODs não é a correção prioritária.

## Exportação no Windows

O backend tenta novamente bloqueios breves de arquivo e só grava conclusão após conferir a integridade do ZIP e a correspondência dos quatro GLBs. Um progress.json momentaneamente indisponível não transforma um export válido em falha. Bloqueios persistentes ainda produzem erro, com diagnóstico local. O estado histórico do triciclo não foi reescrito.

Experimentos reproduzíveis em scripts/experiment_blind_paint.py e scripts/experiment_oblique_paint.py. Resultados internos em data/experiments/blind-oblique-paint-v1, sem substituir os modelos originais.

