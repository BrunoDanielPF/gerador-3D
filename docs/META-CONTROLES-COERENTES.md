# Meta: referências coerentes, forma e aparência

Meta registrada em 11/12/2026. O objetivo operacional é executar uma sequência mensurável de investigação, preservando controles e recusando regressões. A execução de um experimento não implica aprovação de sua hipótese nem qualidade comercial.

| Etapa | Entrega e decisão | Estado |
| --- | --- | --- |
| 1. Controle 3D conhecido | Oito vistas renderizadas da mesma malha; reconstrução com quatro cardinais; avaliação nas quatro oblíquas e posições de superfície | Rodada executada: oito inferências e quatro controles; nenhuma mudança geral aprovada |
| 2. Consistência e enquadramento | Câmeras conhecidas e teste epipolar; ablação entre recorte nativo e canvas preservado | Câmeras conhecidas conferidas; auditoria canônica executada. Identidade/visibilidade dos pontos originais continuam pendentes |
| 3. Aparência única | Mestre pintado uma vez e transferência limitada aos LODs, contra projeção independente na mesma geometria | Executada nos quatro controles e três LODs: ganho de 0,7%–1,1%, insuficiente |
| 4. Transferência e Godot | Protocolo congelado, entrada nova reservada, conferência de materiais e importação no Godot | Robô novo e 49 arquivos no Godot conferidos; fidelidade generalizável e revisão final continuam pendentes |

## Protocolos congelados da rodada

- Quatro controles conhecidos: pescador, gato, capivara e baú. As malhas texturizadas existentes passam a ser a origem das referências sintéticas, incluindo seus defeitos. Elas são alvos conhecidos para testar reconstrução inversa; não substituem as imagens originais como objetivo de fidelidade.
- Oito câmeras com alvo, distância, FOV e elevação compartilhados. Quatro vistas cardinais condicionam o motor; oblíquas ficam fora do enquadramento.
- Hunyuan3D-2mv Turbo, revisão de pesos já instalada, seed 12345, oito passos e extração 256. Sem redução ou exclusão de fragmentos da saída neural.
- Enquadramento compartilhado por malha, ajustado pelas quatro silhuetas cardinais. Os limites e uso das dimensões da origem são explícitos; não há câmera individual ajustada por oblíqua.
- E03 utiliza geometria congelada, atlas do mestre em 1.024 px e os mesmos tamanhos de textura por LOD nas duas variantes. Transferência limitada a 2% da extensão e cosseno de normais de pelo menos 0,8; a falha de correspondência usa a mesma projeção de referência como fallback. Essa regra não identifica semanticamente componentes próximos.
- Preservar as referências e GLBs originais por hash. Publicar apenas imagens reais, relatórios curados e código; registrar custo, limitações, abstenções e casos recusados.

## Condições para concluir a meta

Registrar o resultado de cada etapa, inclusive hipóteses recusadas; distinguir ganho numérico de revisão visual e de adoção. Atualizar README e plano de pesquisa, executar as verificações apropriadas e publicar código/documentação. Aprovação do padrão exige ganho válido em diferentes classes e avaliação da entrada reservada. Uma rodada sem candidato aprovado não conclui a meta de qualidade. Registrar os resultados, manter as pendências e executar a hipótese seguinte sem reduzir o objetivo ao que já passou nos testes.


## Evidência consolidada — 12/12/2026

[Relatório da rodada](CONTROLES-COERENTES-E-ATLAS.md), com imagens reais e hashes. Dez inferências novas, quatro mestres pintados e transferência aos três LODs, controle de pintura na própria superfície e robô novo. A cena de entrega Godot foi integrada às novas exportações e validada no ZIP real. Os arquivos GLB originais permanecem preservados.

O conjunto com geometria/câmeras exatas apresentou erro RGB de 0,005–0,022 na repintura. Isso confirma uma condição de funcionamento do projetor, sem atribuir quantitativamente a perda dos desenhos originais a uma única causa. Nenhuma correção de rosto ou uniformização da pintura foi aprovada. A meta permanece ativa.

Próxima hipótese: uma transformação afim 2D única para todas as vistas, normalizando a ocupação do canvas sem recortes independentes. Testar primeiro no controle coerente e depois nas imagens originais, com parâmetros congelados e avaliação reservada. E03 também deve investigar uma aparência contínua na superfície, evitando a dupla amostragem do atlas. A identidade das correspondências, revisão visual e fechamento topológico dos exports seguem obrigatórios antes de adoção.
