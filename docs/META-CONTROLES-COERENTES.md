# Meta: referências coerentes, forma e aparência

Meta registrada em 11/12/2026. O objetivo operacional é executar uma sequência mensurável de investigação, preservando controles e recusando regressões. A execução de um experimento não implica aprovação de sua hipótese nem qualidade comercial.

| Etapa | Entrega e decisão | Estado |
| --- | --- | --- |
| 1. Controle 3D conhecido | Oito vistas renderizadas da mesma malha; reconstrução com quatro cardinais; avaliação nas quatro oblíquas e posições de superfície | Rodada executada: oito inferências e quatro controles; nenhuma mudança geral aprovada |
| 2. Consistência e enquadramento | Câmeras conhecidas e teste epipolar; ablação entre recorte nativo e canvas preservado | Câmeras conhecidas conferidas; auditoria canônica executada. [Identidade e visibilidade auditadas](OITO-REFERENCIAS.md). Apenas 1 de 20 projeções dentro da tolerância, deformação recusada |
| 3. Aparência única | Mestre pintado uma vez e transferência limitada aos LODs, contra projeção independente na mesma geometria | Executada nos quatro controles e três LODs: ganho de 0,7%–1,1%, insuficiente |
| 4. Transferência e Godot | Protocolo congelado, entrada nova reservada, conferência de materiais e importação no Godot | Robô, lanterna e [chaleira](CHALEIRA.md) avaliados. Preservação de topologia opcional em jogos. Pintura experimental sem promoção geral |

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

## Segunda rodada — enquadramento e cabeça frontal

A transformação afim comum foi executada em quatro controles coerentes e nos quatro desenhos originais: 12 inferências novas, além de quatro controles nativos reutilizados por hash. Passou no critério local de pescador/baú coerentes, mas falhou nos quatro desenhos. As quatro médias de posição de superfície melhoraram no alvo conhecido; regressões de contorno impedem adoção geral. A hipótese paralela eliminou oito conflitos laterais entre pares, mas manteve erros oblíquos e não foi calibrada nem adotada.

Seis inferências de cabeça frontal, com dois motores e três personagens, apresentaram detalhes reconhecíveis na frente sem preservar suficientemente as outras vistas. Uma avaliação de yaw incorreto foi corrigida sem novas inferências. O baú permaneceu controle explicitamente sem rosto. Três consultas do campo de cor aprendido e duas avaliações sobre superfície congelada testaram aparência contínua: nenhuma superou a projeção cardinal na média reservada. Uma falha de orientação de faces na capivara foi identificada e corrigida no experimento, sem fechar seus buracos. A geração padrão permanece preservada.

[Relatório da segunda rodada, imagens e recusas](ENQUADRAMENTO-E-CABECAS-FRONTAIS.md).

O piloto de posicionamento também foi executado: nove similaridades compartilhadas, máscaras cardinais para ajuste e oblíquas reservadas, sem novas inferências. O gato TripoSR melhorou 17,6% contra sua própria posição anterior, com estabilidade oblíqua, mas permaneceu pior que o controle reajustado; capivara TripoSR melhorou 13,4% na média com regressões por vista. Nenhum candidato final. 333 testes Python e 32 JavaScript aprovados.

## Terceira rodada — recortes e calibração

Restauração exata e reprodução RGBA das 32 vistas legadas. Novos uploads registram a transformação usada, sem mudar seus pixels. Executados 32 ajustes com duas famílias de câmera e quatro malhas conhecidas: erro médio de posição reservado de 0,64–1,72 px na família correta após restauração. Oito ajustes nos mestres/desenhos originais não superaram as câmeras anteriores em contorno; os pontos faciais continuaram inconsistentes. Nenhuma câmera promovida e nenhuma deformação autorizada por esses pontos. 337 testes Python passaram. [Evidência e comparações](RECORTES-E-CALIBRACAO-COMPARTILHADA.md).

## Quarta rodada — TripoSG e orçamento equivalente de câmeras

Quatro inferências TripoSG com 50 passos, 2.048 tokens e extração 256 concluíram localmente, com offload, em 116,5–120,1 s por objeto. Saídas fechadas de 219–488 mil triângulos, sem redução. O pico de alocação Torch foi de cerca de 3.161 MiB na GPU de 6 GB; não é uma medição de toda a memória do dispositivo. A primeira tentativa encontrou incompatibilidade Float/Half no decoder, recuperada usando latentes salvos; o benchmark final gerou os quatro casos sob o mesmo contexto de precisão.

Nenhum caso passou com as câmeras anteriores. Oito ajustes de câmera novos, com protocolo secundário congelado antes de observar as pontuações, também não aprovaram substituição. Baú melhorou 10,3% nas oblíquas, com regressões nas cardinais. Os resultados não comprovam correção facial ou de pintura. [Relatório e comparações](TRIPOSG-E-CALIBRACAO-EQUIVALENTE.md).

Próxima investigação: representação conjunta de forma e aparência, para reduzir dependência de projeções divergentes. A compatibilidade da implementação comunitária trellis.cpp está sendo preparada isoladamente; ainda não é opção de produção ou melhoria aprovada. Manter redução de faces desativada, saída nativa preservada, classes diferentes e avaliação de pintura sobre geometria congelada. Permanecem pendentes identidade/visibilidade confirmadas, candidata estável, teste final em outra entrada congelada, fechamento topológico e Godot dos novos exports. A meta continua ativa.

## Quinta rodada — campo nativo e UV congelado

Seis execuções de trellis.cpp/TRELLIS.2 concluíram; o perfil-base foi testado nos quatro controles. Compatibilidade local confirmada, qualidade não aprovada: quatro comparações primárias e oito calibrações novas recusaram a troca. Saídas densas, sem redução, ainda apresentaram artefatos e topologia não manifold. A transferência campo→UV foi medida sobre superfície idêntica: Xatlas reduziu 64,7% do erro contra Box UV no pescador, sem demonstrar ganho sobre o projetor existente, que já emprega Xatlas. 340 testes Python passaram. [Resultados e comparações](FORMA-APARENCIA-NATIVA-E-UV.md).

A meta permanece ativa. Priorizar controle da implementação e condicionamento multivista antes de repetir aumentos de resolução ou reparos de pintura sobre campos que já perderam detalhes. Nova entrada, transferência aos LODs e Godot do candidato final continuam pendentes; nenhum resultado experimental foi aplicado à geração padrão.

## Protocolo reservado da lanterna

[Reconstrução, pintura, topologia e Godot](LANTERNA.md) executados com protocolo congelado antes da inferência. Sete GLBs passaram no Godot. A variante foi recusada pelo ganho de 3,77% no LOD0 e pela topologia bruta do LOD2. O exportador atual fechou 15 de 15 malhas no controle separado. A alternativa preservou também a contagem de componentes em todos os níveis. Próxima comparação prevista sobre os cinco objetos de desenvolvimento com a mesma pintura e revisão dos detalhes finos. Uma nova prova independente será necessária para outra candidata.

### Preservação de detalhes em cinco objetos

[Comparação dos 30 GLBs pintados](DETALHES-LOD.md) concluída. O candidato geométrico melhorou profundidade e contorno nos 120 pares com o mestre, com aprovação estrutural no Godot. O erro de pintura frente às referências caiu em apenas 28 de 60 diagonais. Permanecem a prova independente do redutor e a melhoria da pintura de origem.

### Avaliação reservada da chaleira e integração

[Protocolo congelado e validação](CHALEIRA.md). O redutor passou nos três níveis e está disponível como opção de jogos. O Godot validou os 13 arquivos de estudo e mais três do pacote integrado. A pintura melhorou nesta entrada, mas continua fora do padrão pelo histórico das demais classes. A repetição com três sementes e a revisão das correspondências originais permanecem como verificações de generalização.
