# Plano de evolução da reconstrução e da pintura

## Prioridade atual

O [estudo do triciclo](RODAS-TRICICLO.md) validou a troca das três rodas, o fechamento do corte e a articulação em dois eixos. A próxima etapa consiste em separar caixa, banco e guidão para corrigir a pintura superior. A generalização da troca exige uma segunda prancha de triciclo, validação com ângulos reservados e detecção completa dos dois pares de rodas em veículos de quatro rodas.

O [estudo de peças completas](PECAS-COMPLETAS.md) fornece os candidatos para a substituição. Robô, rádio e baú permanecem controles contra falsas detecções.

A [validação de volumes independentes](VOLUMES-INDEPENDENTES.md) cobre associação de máscaras a componentes existentes nas oito vistas, reconstrução de regiões ausentes e pintura exclusiva das novas peças. A próxima validação deve identificar peças de malhas sem rótulos, medir a fidelidade da pintura nas partes originais e reduzir o custo das adições em triângulos. Preservar as comparações por vista e as verificações de movimento no Godot.

O [estudo de profundidade por componente](PROFUNDIDADE-COMPONENTES.md) cobre três metas de pesquisa.

1. Ajustar a geometria de cada peça com uma rede local e proteger os pontos de união.
2. Cruzar as oito silhuetas para estimar limites de profundidade e conferir o resultado no GLB exportado.
3. Validar em personagens inéditos e pranchas ilustradas com preservação dos controles.

Para promover o método à plataforma, a próxima validação deve substituir os quadrantes por máscaras correspondentes de peças nas oito vistas e demonstrar ganho em ilustrações externas, incluindo ângulos reservados para avaliação.

A [avaliação regional](RECONSTRUCAO-REGIONAL.md) registra o ajuste de proporções da cabeça, a continuidade nas rodas e a influência dos acessórios no movimento. O README apresenta funcionalidades e resultados vigentes. Comparações, critérios de aceitação e recusas ficam nos relatórios de pesquisa.

1. A [avaliação por região facial](REGIOES-FACIAIS.md) mede boca, olhos e bigodes. Priorizar a preservação simultânea da largura e do contorno do perfil, ancorar os olhos em relação às orelhas e verificar os vazamentos da textura UV sob a boca. O [estudo de visibilidade e retratos](VISIBILIDADE-RETRATOS.md) inclui o pescador sem veículo. Ampliar o conjunto com outros personagens de olhos abertos e dados anotados, verificando relevo, continuidade da barba e encaixe entre orelhas e chapéu. Medir também o custo da passagem de profundidade para malhas densas.
2. Reduzir a descontinuidade nas rodas do nível 2 sem perder as estampas. Verificar o percentil 95 em cada nível.
3. Validar os pesos em novos personagens com acessórios e medir a transição junto às mãos e ao cinto. Conferir a deformação global no nível 1.

## Escopo original

Criado em **11/12/2026**. Referência inicial do código: `2730b50`.

**Objetivo:** obter modelos estáticos com forma, profundidade, posições e pintura suficientemente fiéis às referências para uso em jogos. A geração deve funcionar em diferentes classes de objetos. O modo experimental de animação preserva os arquivos estáticos de referência.

Este arquivo organiza as próximas explorações. Os critérios novos abaixo são **propostas para os próximos experimentos**, não resultados alcançados nem funcionalidades já implementadas. O [plano anterior](PLANO-IMPLEMENTACAO.md) e os relatórios permanecem como histórico; este passa a orientar a ordem das explorações de arquitetura.

## Rodada de nitidez, rosto e colisão

[Resultados e critérios](PINTURA-E-COLISAO.md). A projeção frontal controlada foi avaliada nos dois veículos e em dois controles negativos. O atlas integral melhorou as 80 comparações de cor e bordas contra os mestres. O teste de movimento verificou oito novos ossos no pescador, as peças internas e ferragens do baú e 66 corpos de colisão nas 12 cenas. A validação móvel da rodada utilizou emulador. Mantêm-se pendentes o ensaio em aparelho físico, a correspondência facial em personagens inéditos, a separação de acessórios deformáveis e testes de contato em jogo.

## Validação de articulação e uso em jogos

A [rodada de articulação](ARTICULACAO.md) avaliou seis frentes. A análise inicial das referências e o corte do mestre produziram pivôs compartilhados entre níveis. As observações de membros, acessórios e rosto permanecem diagnósticas. O interior do baú recebeu uma cavidade geométrica. O visualizador passou a reproduzir os clipes de ossos rígidos. O Godot validou 15 arquivos e o Android emulado forneceu três séries de medições.

Próximos critérios de adoção geral incluem identidade bilateral em personagens inéditos, redução do erro visual em níveis leves, encaixe de fechos e dobradiças, colisores por componente e medições em dispositivos físicos. A geração estática continua como controle.

## Meta de reconhecimento semântico e reconstrução por partes

[Primeira rodada concluída](PECAS-RIGIDAS.md). Seis GLBs avaliados, quatro separados e dois encaminhados para revisão. As 32 vistas de repouso conservaram a silhueta. Dez pivôs passaram por 200 poses no Godot. A adoção permanece opcional por linha de comando. Os próximos controles devem avaliar modelos inéditos, correspondência de pivôs entre níveis de detalhe, interiores expostos e custo em dispositivos móveis antes da integração automática.

## Fechamento da rodada multivista

1. [Controles conhecidos](CONTROLES-COERENTES-E-ATLAS.md). Quatro malhas com oito vistas cada, duas variantes de enquadramento por malha e quatro diagonais reservadas. A troca geral de enquadramento foi recusada.
2. [Câmeras e identidade](OITO-REFERENCIAS.md). Nos 240 pares sintéticos o desvio epipolar máximo ficou abaixo de 0,000001 px. Nas pranchas desenhadas, apenas uma das vinte projeções faciais passou pela revisão. Deformação suspensa até confirmação independente das marcações.
3. [Aparência e redução](DETALHES-LOD.md). Transferência de pintura insuficiente nos quatro controles. A preservação opcional de topologia melhorou profundidade e contorno nos 120 pares medidos contra o mestre.
4. [Validação independente](CHALEIRA.md). Duas gerações da chaleira passaram diretamente e uma exigiu ensaio separado após recusa. As três séries foram verificadas no Godot. A próxima hipótese é revisar as marcações com anotação independente antes de alterar a geometria facial.

## 1. Diagnóstico que orienta a mudança

| Eixo | Evidência atual | Implicação para o plano |
| --- | --- | --- |
| Forma e câmeras | Há pontos faciais que se aproximam das observações no espaço livre, mas não encaixam na superfície visível | Investigar forma, associação e calibração antes de apagar pintura |
| Modelo gerador | O padrão usa Hunyuan3D-2mv Turbo, quatro referências cardinais, oito passos e extração 256 | Comparar outros motores sem confundir resolução de extração 3D com resolução da imagem |
| Resolução e passos | Turbo 384 e Standard 384/30 passos já foram executados; mais faces não resolveram as falhas consistentemente | Reutilizar resultados compatíveis; não repetir “aumentar resolução” como hipótese nova |
| Pintura | O exportador reduz a geometria e aplica aparência em cada LOD; projeções divergentes podem criar emendas e marcas repetidas | Investigar uma aparência comum no mestre e transferência aos LODs |
| Reconhecimento facial | Componentes escuros e detector genérico confundem olhos, sobrancelhas, boca e barba | Identidade facial precisa de confirmação; contagem de marcas não autoriza remoção |
| Hardware | RTX 3050 Laptop com 6 GB; reconstrução e etapas de pintura já executadas com offload | Medir custo e memória por etapa; separar falha de qualidade de falta de memória |
| Referências | Pranchas desenhadas podem conter proporções e elementos inconsistentes entre vistas | Conferir coerência das entradas; oito imagens não garantem um único objeto geometricamente consistente |

Os últimos ensaios melhoraram a capacidade de diagnosticar e recusar regressões. **Ainda não demonstraram correção segura da duplicação facial.** A prioridade passa a ser produzir ganhos verificáveis no resultado, usando os diagnósticos como suporte.

Fontes locais: [perfis da capivara](PERFIS-GEOMETRIA-CAPIVARA.md), [perfis do pescador](PERFIS-GEOMETRIA-PESCADOR.md), [contornos entre modelos](CONTORNOS-ENTRE-MODELOS.md), [correspondências faciais](CORRESPONDENCIAS-FACIAIS.md) e [pintura neural](PINTURA-NEURAL.md).

## 2. Conjunto de avaliação e controles

| Caso | Controle local congelado | O que deve revelar |
| --- | --- | --- |
| Pescador | `0cdd7e51-862f-46e7-80d8-4a2642fc30ee` | Rosto com olhos abertos/barba, roupa e acessório fino |
| Gato com veículo | `70563453-41f7-4c18-99b0-1822614d8890` | Separação entre personagem e rosto decorativo do veículo |
| Capivara com veículo | `58e682a2-907f-4925-98d4-373c755b190e` | Olhos fechados, focinho, estepe e emendas entre peças |
| Baú | `ab425c5c-d447-4f1c-a1bb-5158c958e35c` | Volume rígido, tampa, ferragens e controle sem rosto |
| Caso novo reservado | A selecionar antes da escolha final de parâmetros | Verificar transferência do método para uma entrada ainda não usada no desenvolvimento |

Os quatro primeiros casos já influenciaram o desenvolvimento. Não devem ser apresentados como testes cegos. A seleção do quinto caso precisa ser registrada antes da rodada final; se seus resultados orientarem alterações, ele passa a integrar o desenvolvimento e outra entrada precisa ser reservada.

Para cada controle, registrar hashes das imagens originais, recortes preparados, máscaras, GLBs e configurações. Avaliar a validade das máscaras: regiões ambíguas recebem `não disponível`, sem inventar um valor favorável. Informar a cobertura da avaliação e as abstenções.

Usar a prancha completa para conferir coerência, quatro vistas compatíveis com o motor atual para gerar a forma e vistas excluídas do ajuste local para verificar o resultado. Não fornecer oito imagens a um motor treinado para quatro posições sem um adaptador/modelo que suporte isso.

## 3. Experimentos priorizados

| ID | Hipótese / mudança | Comparação principal | Estado atual |
| --- | --- | --- | --- |
| E00 | Um protocolo único permite localizar a origem da perda | Mestre versus LOD; cinza versus pintado; câmeras fixas versus recalibradas | Concluído como diagnóstico em 11/12/2026; [resultados](AUDITORIA-MESTRE-LOD-PINTURA.md) |
| E01 | Outro reconstrutor oferece um mestre melhor que o atual | Motores com as mesmas referências disponíveis e avaliação equivalente | Pilotos de perfis e arquiteturas executados; nenhum motor promovido |
| E02 | Calibrar câmeras e corrigir forma em conjunto reduz incompatibilidades | Câmera apenas, forma apenas e ajuste conjunto | Pilotos conjuntos, faixas e regiões executados; correção de forma não validada |
| E03 | Uma aparência única no mestre reduz deriva entre vistas e LODs | Pintura por LOD atual versus mestre pintado e transferência | Atlas único e piloto de campo aprendido executados; sem ganho reservado suficiente |
| E04 | Pontos assistidos permitem separar erro de detecção de erro de reconstrução | Automático versus pequeno conjunto de marcações verificadas | Marcações assistidas e auditoria epipolar executadas; confirmação semântica pendente |
| E05 | O ganho se mantém fora dos casos conhecidos e nos exports | Método candidato versus controle no caso reservado e no Godot | Robô reservado e entrega Godot verificados; fidelidade generalizável e topologia continuam pendentes |

### E00 — Medir a perda por etapa

**Primeira entrega executável.** Montar um manifesto de benchmark e uma matriz de renderizações reproduzível. Congelar a versão de código, pesos, sementes e entradas antes de executar os candidatos.

Comparar, para cada caso:

1. Mestre original sem pintura.
2. LOD principal sem pintura, com câmeras iguais às do mestre.
3. LOD principal pintado, com a mesma câmera e iluminação.
4. Outros LODs, para medir a perda adicional de redução/transferência.

Manter dois protocolos de câmera separados: um com câmeras do controle fixas, outro com recalibração permitida para todos os candidatos sob o mesmo orçamento. Reservar observações locais para validar a recalibração. O primeiro pode favorecer o controle; o segundo pode esconder erros de forma se for julgado apenas pela silhueta usada no ajuste. Nenhum dos dois, sozinho, é prova de superioridade geométrica.

**Saída:** relatório por etapa e caso, imagens recortadas reais, hashes, tempos e classificação do gargalo provável: entrada, câmera, forma, redução, aparência ou evidência insuficiente. Permitir mais de uma causa e registrar incerteza.

### E01 — Comparar motores intercambiáveis

Introduzir uma interface de reconstrução que receba referências identificadas/configuração e devolva malha mestre, sistema de coordenadas, motor, revisão, parâmetros, tempo e memória. Separar a geração da exportação, da pintura e da avaliação.

Comparações iniciais:

- Controle Turbo atual e resultados Standard já existentes, reaproveitados apenas quando os hashes e o protocolo forem compatíveis.
- Um motor alternativo com suporte e requisitos verificados, antes de desenvolver correções específicas para sua saída.
- Para motores com uma imagem de entrada, registrar essa diferença e comparar também um controle com informação equivalente. Não atribuir toda diferença de qualidade somente à arquitetura quando as entradas mudam.

TRELLIS.2 é um candidato de pesquisa, não uma substituição aprovada. O repositório oficial consultado informa GPU com pelo menos 24 GB e testes em Linux. Isso está fora do ambiente local atual. Um ensaio em outro equipamento pode medir o benefício antes de decidir sobre hardware; ambiente, acesso e eventual orçamento continuam pendentes de definição. Nenhum recurso remoto foi contratado por este plano.

Começar com uma semente e os quatro casos conhecidos. Só os candidatos promissores avançam para três sementes, com custo documentado. Comparar malhas densas antes da redução, sem usar número de faces como nota de fidelidade.

**Decisão:** adotar, manter como opção, descartar ou registrar incompatibilidade de execução. A falha de instalar/rodar um motor não conta como evidência de qualidade inferior.

### E02 — Ajustar câmeras e forma com evidência comum

Criar um otimizador regional que combine silhuetas, contornos de componentes e pontos internos confirmados. Fixar escala/origem e uma referência de câmera para evitar soluções equivalentes que apenas deslocam tudo. Limitar movimentos/deformações e preservar topologia, orientação e peças protegidas.

Comparar três variantes com as mesmas observações: câmera apenas, forma apenas e ajuste conjunto. Avaliar nas vistas reservadas. Não ajustar a câmera usando a mesma marca que será anunciada como validação independente.

Olho, sobrancelha e decoração de veículo precisam de identidades distintas. Caixas de focinho entram como regiões; seus centros não se tornam automaticamente pontos anatômicos. Contradições entre desenhos devem poder produzir abstenção, em vez de forçar um encaixe impossível.

**Decisão:** seguir para pintura apenas onde houver melhora de forma/registro validada. Quando a identidade dos pontos impedir essa análise, executar E04 para investigar o limite da automação.

### E03 — Pintar o mestre e transferir a aparência

Construir um mestre com aparência coerente antes de exportar os LODs. Comparar esse caminho com o atual, que aplica a aparência depois da redução de cada LOD. Usar a mesma geometria mestre para isolar o efeito da nova pintura.

Investigar seleção de fontes por componente, otimização das transições no atlas e uma localização única para olhos, boca e estampas. Testar máscaras de identidade, visibilidade e regiões incertas separadamente. Cores estimadas precisam continuar distinguíveis de cores observadas.

Transferir cor e relevo do mestre aos LODs por correspondências limitadas à mesma superfície/componente. Medir se pneu recebe carroceria, se uma marca se repete, se acessórios perdem pintura e se aparecem emendas novas. Normais não corrigem uma silhueta incorreta.

**Decisão:** manter a arquitetura nova somente se reduzir falhas sem degradar marcas legítimas, cobertura ou consistência entre LODs. Promover forma e aparência em etapas separadas para identificar a origem do ganho.

### E04 — Revisão assistida de poucos pontos

Adicionar uma ferramenta opcional para confirmar identidade e marcar aproximadamente 4–8 pontos úteis por vista selecionada, conforme o objeto. Exemplos: olhos/nariz em personagens; centro e borda de estepe em veículos; cantos e ferragens no baú. Não exigir o mesmo conjunto anatômico de todas as classes.

Registrar pontos, visibilidade, papel e modelo de origem. Permitir indicar “não visível” e corrigir uma associação errada. Nunca tratar uma marca estimada como observação confirmada.

Comparar automático e assistido nas mesmas imagens. Se ambos falham no encaixe, investigar motor/forma/câmera. Se o assistido melhora e o automático falha, priorizar o reconhecimento de identidade/pontos. Medir também o tempo de intervenção para avaliar utilidade prática.

**Decisão:** oferecer revisão como recurso de produção quando trouxer ganho comprovado, enquanto a automação evolui. Guardar os exemplos corrigidos com procedência; treinamento de um modelo próprio seria outra etapa, dependente de dados adequados e avaliação separada.

### E05 — Generalização, integração e entrega

Congelar parâmetros do candidato antes de abrir o caso novo reservado. Conferir a qualidade em todos os ângulos, a pintura, os três LODs e a importação no Godot. Manter o pescador como exemplo principal do README e outros casos como evidência comparativa.

Se o caso reservado falhar, registrar a falha sem ajustar silenciosamente o método e continuar chamando esse caso de cego. Atualizar o estado para “ganho limitado aos casos conhecidos” quando essa for a evidência disponível.

**Saída:** opção revisável no navegador, GLBs válidos, comparação antes/depois, limitações documentadas e uma decisão explícita sobre o padrão. Animação permanece posterior a essa revisão estática.

## 4. Métricas e critérios propostos

Os limites devem ser definidos no manifesto **antes** de medir os novos candidatos. Alterações posteriores criam uma rodada nova, com justificativa e repetição dos controles; não reclassificam uma tentativa anterior como sucesso.

| Dimensão | Medida | Critério proposto para avançar |
| --- | --- | --- |
| Forma global | IoU e erro simétrico de contorno por vista | Ganho mediano de pelo menos 10% no erro reservado em pelo menos três dos quatro casos conhecidos; nenhuma vista válida perde mais de 0,005 de IoU ou piora mais de 5% no erro |
| Posições internas | Erro de reprojeção de pontos com identidade confirmada | Redução de pelo menos 20% na mediana reservada; nenhuma observação válida piora mais de 2 px, em referências de 512 px |
| Identidade facial | Revisão de olhos, sobrancelhas, nariz e boca, apoiada por correspondências | Nenhuma duplicação nova ou remoção de marca legítima; contagem de componentes escuros sozinha não aprova |
| Pintura | Erro regional, continuidade nas emendas e contaminação entre componentes | Redução de pelo menos 10% no erro regional reservado; nenhuma contaminação nova ou perda de estampa na revisão |
| LODs e materiais | Correspondência com o mestre, atributos, textura e importação | Três LODs dentro dos orçamentos, sem perda de atributos necessários e com importação Godot válida |
| Cobertura da avaliação | Casos/vistas/regiões válidos e abstenções | Mostrar denominadores; métrica indisponível impede aprovação naquela dimensão |
| Eficiência | Tempo, pico alocado/reservado, memória do processo/driver quando disponível | Registrar qualidade versus custo; pico PyTorch não representa toda a VRAM |
| Transferência | Caso novo reservado e três sementes dos candidatos promissores | Ganho persistente, sem depender de uma semente escolhida pelo melhor resultado |

Esses critérios são portas de avanço de pesquisa, não garantias de qualidade comercial. Um ganho pode justificar somente uma opção experimental ou um perfil específico; mudança global de padrão exige avaliação válida nas classes relevantes e revisão visual. Os valores podem precisar de calibração em uma rodada piloto explicitamente identificada.

## 5. Registro obrigatório por experimento

Cada execução recebe um ID, pasta própria e relatório com:

- Hipótese, comparação, variável principal e diferenças inevitáveis entre variantes.
- Commit do código, motor/revisão/licença, configurações, sementes e hashes de entradas/controles.
- Vistas usadas em geração, ajuste, seleção e avaliação; registrar usos distintos da mesma vista.
- Estado: planejado, executando, concluído, recusado, aceito para revisão ou inconclusivo por falta de recurso/evidência.
- Métricas por caso/vista/região e valores indisponíveis; tempo e memória com a etapa efetivamente medida.
- Imagens e GLBs reais, preservação dos controles, regressões e grau de confiança na interpretação.
- Decisão, justificativa, próxima hipótese e indicação explícita de aplicação ou não ao padrão.

Registrar implementação, execução, ganho medido e promoção como acontecimentos separados. Um script funcionar, um teste passar ou um ensaio terminar sem editar pixels não significa melhora visual.

Modelo de ficha:

```text
ID / data:
Hipótese e variável principal:
Controle / commit / hashes:
Casos e sementes:
Vistas de ajuste / vistas reservadas:
Critérios definidos antes da execução:
Qualidade antes → depois por caso e região:
Cobertura / abstenções / regressões:
Tempo / memória / ambiente:
Artefatos reais:
Decisão e aplicação ao padrão:
Próxima ação:
```

## 6. Ordem imediata e acompanhamento

| Ordem | Entrega | Evidência necessária para encerrar |
| --- | --- | --- |
| 1 | E00: manifesto e diagnóstico da perda por etapa | Quatro controles, imagens/hash/configuração conferidos e relatório reproduzível |
| 2 | E01: interface de motores e benchmark inicial | Comparação equivalente, limitações de entrada/ambiente explícitas e decisão por motor |
| 3 | E04 piloto e E02 | Separação mensurável entre falha de identificação e falha de ajuste/forma |
| 4 | E03: aparência no mestre | Comparação isolada, emendas/estampas conferidas e transferência aos LODs |
| 5 | E05: caso reservado e integração | Resultado fora dos casos conhecidos, revisão Godot e decisão sobre padrão |

A interface de motores e a preparação do benchmark podem avançar localmente enquanto se define um ambiente para o candidato mais pesado. Se o diagnóstico E00 apontar uma perda dominante em uma etapa posterior ao gerador, essa evidência pode antecipar E02/E03; registrar a mudança de prioridade.

Ao encerrar cada rodada, atualizar este arquivo, o [registro de progressão](PROGRESSAO.md) e o README com resultados reais e limites. Fazer commit e push das mudanças de código/documentação, preservando dados privados, pesos e artefatos completos fora do Git. Publicar apenas as imagens e medidas curadas para documentação.

## 7. Fontes técnicas e limites de hardware

Consultadas em 11/12/2026:

- [Hunyuan3D-2 — modelos e requisitos](https://github.com/Tencent-Hunyuan/Hunyuan3D-2#-models-zoo): documentação informa 6 GB para forma e 16 GB para forma e textura no fluxo descrito. Nossos ensaios usam etapas separadas e offload; esses valores não substituem medição local.
- [TRELLIS.2 — instalação e requisitos](https://github.com/microsoft/TRELLIS.2#-installation): candidato de benchmark com requisito oficial de pelo menos 24 GB e ambiente testado em Linux. Compatibilidade, termos e requisitos devem ser reconferidos antes de integração.

O ambiente local continua sendo RTX 3050 Laptop de 6 GB. Compra de hardware não é uma conclusão deste plano. Primeiro medir o benefício de outra arquitetura/motor sob um protocolo comparável.


## 8. Execução E00 — 11/12/2026

**Concluída a rodada de medição**, com quatro controles preservados, mestre/três LODs, dois controles de redução sem reconstrução de rodas, oito vistas, protocolos fixo/reenquadramento compartilhado e comparações reais. Foram publicadas 16 imagens curadas, JSON/CSV e hashes. 246 testes Python e 30 JavaScript passaram. [Relatório e limites](AUDITORIA-MESTRE-LOD-PINTURA.md).

Decisão: o erro de contorno já existe no mestre e muda pouco no LOD 0; relevo e cor exigem avaliação própria. Preservar mapas de normais, comparar motores em E01, priorizar identidade/pontos internos em E02/E04 e preparar a aparência no mestre em E03. O reenquadramento global não foi promovido. Nenhuma correção facial ou mudança de motor foi aplicada. E01–E05 continuam planejadas, e o caso novo reservado ainda será selecionado para uma rodada futura.

Pendência revelada por E00: os LODs 1/2 do gato apresentam 7/8 arestas não manifold após solda exata, sem arestas abertas. E05 deverá validar/corrigir esse caminho antes da promoção; os controles foram preservados e a medição não os declara conformes nesse critério.


## 9. Pilotos de forma/região/pintura — 11/12/2026

Executados quatro ajustes de mestre, oito seleções de pintura oblíqua, duas inferências regionais e quatro transferências limitadas. Nenhuma variante promovida. O controle de cabeça foi corrigido porque o recorte por projeção introduzia cortes; métricas favoráveis em máscaras que excluem componentes não aprovam uma cabeça completa. Pescador: transferência no mestre preservou exterior/topologia, mas ganho reservado abaixo de 1%. Pintura oblíqua sem ganho útil. [Comparações e dados](MESTRE-E-OBLIQUAS.md).

E02 tem pilotos locais executados, sem calibração conjunta completa. E03 recebeu um precursor de seleção de fontes; a aparência única no mestre permanece planejada. E01 ainda exige comparar outro motor, e E04 continua como opção para confirmar regiões/pontos. Prioridade: equivalência e completude das regiões antes de novas otimizações ou montagem de componentes. 258 testes Python e 30 JavaScript nesta rodada.

## 10. Regiões com componentes — 11/12/2026

Executados detector/SAM nas oito vistas dos quatro controles e três novas inferências regionais. A união positiva inclui núcleo, orelhas, chapéu e fruta; cachecol/vara ficam excluídos. Gato frontal usa a seleção compacta acima do veículo dentro de um perfil explícito. Baú permanece sem região facial aceita. A avaliação agora combina contorno com suporte aos centros de componentes em pelo menos duas oblíquas, sem converter cobertura em aprovação semântica.

Capivara: a regional anterior cobria 2/13 observações e a nova, 13/13; componentes voltaram visualmente, mas focinho e estabilidade ainda falham. Pescador/gato pioraram o contorno reservado. Nenhuma candidata promovida e nenhuma pintura alterada. E02 segue parcial; prioridade seguinte: piloto E04 com correspondências internas confirmadas para distinguir identificação de ajuste de forma. E03 depende desse encaixe. E01 e E05 continuam pendentes. [Comparações, limitações e critérios](REGIOES-E-COMPONENTES.md). 271 testes Python e 30 JavaScript passaram.

## 11. Correspondências semânticas e forma — 11/12/2026

Piloto assistido E04 executado com 40 observações 2D, dez identidades de olhos/nariz/narinas e quatro controles, sem detector semântico universal ou confirmação do usuário. As oblíquas reservam os pontos faciais; suas silhuetas participam do registro diagnóstico. O erro mediano da previsão livre diminuiu de 7,215 para 4,904 px no pescador, 9,409 para 8,194 px no gato e 17,670 para 12,097 px na capivara. O nariz do gato apresentou regressão; o focinho não foi validado no conjunto.

Duas deformações do pescador, selecionadas apenas pelo treinamento, preservaram topologia e exterior, mas pioraram a mediana das âncoras reservadas e falharam no contorno local/visibilidade. Gato e capivara não forneceram controles compatíveis de olho e focinho; baú permaneceu sem hipótese facial. Nenhuma variante promovida, câmera de produção alterada ou pintura modificada. Prioridade seguinte: calibração conjunta de poses/pontos com referência frontal fixada, antes de adotar correções de forma; E01 permanece alternativa de comparação de motor. [Protocolo e comparações](CORRESPONDENCIAS-SEMANTICAS.md). 282 testes Python e 30 JavaScript aprovados.

## 12. Ajuste conjunto de poses e pontos — 11/12/2026

Executados doze ajustes principais e 48 testes de estresse nos três personagens; o baú permaneceu sem hipótese facial. Frente fixa, laterais com yaw/pitch limitados, pontos 3D regularizados e interpolação predefinida para oblíquas. Pontos e silhuetas das oblíquas não entram no novo ajuste. Foram comparados centros de órbita na cena/cabeça, com e sem contorno cardinal.

Na variante cabeça/contorno, a mediana reservada mudou de 7,215 para 6,694 px no pescador, 9,409 para 11,724 px no gato e 17,670 para 21,001 px na capivara. Nenhuma variante passou nos critérios combinados de pontos, contorno, superfície e sensibilidade. O ajuste não foi promovido e nenhuma geometria ou pintura foi modificada. E02 permanece parcial. A próxima prioridade passa a E01: comparar perfis/motores com os mesmos recortes, observações e controles, sem ampliar graus de liberdade da calibração sem evidência. [Método, limitações e comparações](AJUSTE-CONJUNTO-POSES-PONTOS.md). 292 testes Python e 30 JavaScript aprovados.

## 13. Preservação densa e comparação de perfis — 11/12/2026

Adotada exportação densa por padrão na interface e API. O orçamento de triângulos não participa da inferência e somente reduz a saída no modo explícito de otimização para jogos. Faces marcadas e substituição geométrica de rodas ficam fora do modo denso. Os quatro controles mantiveram exatamente 224.166/490.578/497.708/373.196 triângulos e suas posições de vértices, mesmo com orçamento de teste de 100. O pescador também concluiu UV real de 1.024 px sobre 224.166 faces, sem redução, em 36,39 s nessa execução; a pintura ainda apresenta emendas.

E01 recebeu uma comparação de perfis da mesma família: três novas inferências regionais Standard, contra Turbo reutilizado com os mesmos recortes, seed e resolução. O erro médio reservado mudou de 6,145 para 6,094 px no pescador, 6,917 para 6,868 px no gato e 10,989 para 10,106 px na capivara. Standard não foi adotado: houve regressões por vista e suporte incompleto a componentes. Âncoras de olhos/focinho também foram avaliadas, sem trilhas conjuntamente consistentes e visíveis; não constituem detecção semântica do relevo da malha. O baú não recebeu inferência facial e permaneceu controle da exportação.

Próxima prioridade: outra arquitetura, quando viável no ambiente, e ablações que separem efeitos de pré-processamento, limpeza de fragmentos e modelo. A comparação Standard não é uma mudança de arquitetura nem demonstra que aumentar passos resolva o problema. [Resultados, imagens e modos de exportação](MALHA-DENSA-E-PERFIS.md). 297 testes Python e 32 JavaScript aprovados.


## Comparação controlada de motores e profundidade — 11/12/2026

E01: oito inferências nativas, TripoSR/mini × pescador/gato/capivara/baú, mesma frente, resolução 256 e malha sem redução. Avaliação v3 corrige orientação das faces e fixa profundidade do centro; reutiliza as oito inferências originais por hash. Mini reduz a média reservada nos quatro casos, mas piora a frente e não passa nos critérios. Limpeza isolada sem ganho suficiente. Nenhum motor promovido.

E02: oito transferências de profundidade ao longo dos raios, em duas intensidades. Frente idêntica ao controle, topologia/base preservadas. Gato melhora 16,8% na média reservada, com regressão por vista; pescador/capivara têm ganho insuficiente, baú também regride por vista. Nenhuma variante promovida. Próxima hipótese: três faixas suaves de altura ajustadas por frente/laterais/traseira, preservando as quatro oblíquas para avaliação. E03 e E05 permanecem pendentes. 309 testes Python, 32 JavaScript e sintaxe aprovados. [Resultados, imagens e limites](MOTORES-E-PROFUNDIDADE.md).


## E02: faixas de profundidade, sensibilidade e mestres atuais — 11/12/2026

Executados quatro ajustes iniciais, oito reajustes com máscaras contraídas/expandidas em dois pixels, seleção conservadora das doze configurações e quatro ajustes nos mestres multivista atuais. Frente preservada por deslocamento nos raios; seleção utiliza somente geometria e três vistas cardinais, com avaliação nas quatro oblíquas. O proxy de 8.000 faces é exclusivo do cálculo; saídas permanecem densas.

Gato/capivara nos controles de imagem única passaram nos critérios locais após a proteção, com ganhos originais de 6,0%/8,6%, repetidos sob as duas perturbações. A proteção recusou uma inversão de triângulo na capivara expandida e reduziu a intensidade. Pescador/baú sem ganho suficiente. Nos mestres multivista atuais, melhora inferior a 1% ou inexistente: nenhuma variante promovida, nenhuma pintura alterada. Casos conhecidos e câmeras preparadas previamente limitam a generalização.

E02 permanece parcial. Próximo experimento: diagnóstico interno por componente e deformação regional em malhas densas; E03 deve isolar aparência da forma e E05 ainda exige caso novo. 314 testes Python, 32 JavaScript e sintaxe aprovados. [Protocolo, imagens reais e dados](PROFUNDIDADE-POR-FAIXAS.md).


## E02/E04: sondagens regionais e consistência epipolar — 11/12/2026

Executadas seis deformações regionais de cabeça nos mestres densos de pescador/gato/capivara; baú sem intervenção facial. Sondagens de superfície sob marcações frontais ajustam profundidade pelas laterais, sem utilizar pontos oblíquos na seleção. Exterior e projeção frontal preservados, mas nenhuma variante passou nos critérios de treinamento, sondagens reservadas e contorno local. Capivara em 50% apresentou um triângulo invertido e foi recusada. Não há detector validado do relevo anatômico.

Auditoria independente de malha/textura identificou conflito epipolar, com caixas de incerteza ±2 px, em 0/4 pares laterais do pescador, 4/4 do gato e 4/4 da capivara. Nas oblíquas, 3/6, 1/6 e 6/6. Conclusão condicional às câmeras e identidades assistidas: não distingue erro de câmera, anotação ou desenho. Nenhuma geometria/pintura promovida. Próxima investigação deve resolver consistência e visibilidade antes de utilizar essas correspondências como alvos; E03 mantém geometria congelada e E05 exige caso novo. Comparações densas/LOD cinza/mesmo LOD com pintura publicadas, com fontes por hash. 319 testes Python e 32 JavaScript aprovados. [Método e resultados](DIAGNOSTICO-REGIONAL-E-CONSISTENCIA.md).


## Controles 3D coerentes, E03 e Godot — 12/12/2026

Executadas dez inferências Hunyuan MV Turbo: quatro controles conhecidos e um robô procedural reservado, cada um com recorte nativo/canvas preservado. Câmeras exatas, quatro cardinais para geração/enquadramento e quatro oblíquas para avaliação. Uma falha de yaw no baú motivou auditoria secundária com orientação canônica fixa, preservando os resultados anteriores. Canvas preservado passou no critério local do baú, sem transferência consistente às outras classes ou ao robô. Nenhum perfil promovido.

E03: quatro mestres densos pintados em 1.024 px e transferência aos três LODs, comparada à projeção básica independente na mesma geometria. Ganho RGB de 0,7%–1,1%, insuficiente; custos de pintura/gravação do mestre de 37,95–198,45 s. No controle que repinta a própria superfície com câmeras exatas, erro RGB de 0,005–0,022; primeiro raio não reduziu a média. Não há correção facial ou de emendas validada.

Correção de entrega integrada: `model.tscn` e script local ativam cores por vértice no pacote Godot, sem reescrever GLBs. Duas tentativas anteriores falharam em 1/49 materiais e foram preservadas; a cena final passou em 49/49, sem erros registrados. O ZIP do exportador real também foi extraído e carregado com cor e geometria preservadas. A validação não aprova fidelidade, animação, desempenho ou os contatos não manifold conhecidos.

323 testes Python e 32 JavaScript aprovados. Meta de qualidade permanece ativa. Próximo piloto: normalização afim conjunta das vistas, seguida de avaliação nas imagens originais; aparência contínua no mestre permanece alternativa E03. [Relatório e imagens](CONTROLES-COERENTES-E-ATLAS.md) e [meta rastreável](META-CONTROLES-COERENTES.md).

## Enquadramento comum, hipótese paralela e cabeça frontal — 12/12/2026

Executadas 18 inferências geométricas: 12 no enquadramento comum e seis em recortes frontais de cabeça. Quatro controles nativos foram reutilizados por hash. A transformação afim única passou nos critérios locais de dois controles coerentes, sem ganho nos quatro desenhos originais; nenhuma mudança geral. A auditoria de posições de superfície apresentou médias melhores nos quatro alvos conhecidos, mas não substitui a avaliação de contorno ou prova fidelidade dos desenhos.

A hipótese paralela eliminou oito conflitos de pares laterais, mantendo erro mediano reservado de 6,36–9,68 px: sem calibração ou adoção. Cabeças frontais recuperaram relevo local reconhecível, sem estabilidade lateral; nenhum motor promovido. Uma primeira avaliação com yaw incorreto do TripoSR foi corrigida usando as mesmas inferências, mantendo o registro anterior.

E03 recebeu um piloto de campo de cor aprendido sobre superfície congelada: três codificações de aparência, sem nova extração. Frente observada melhorou a frente utilizada na pintura, mas não superou a projeção cardinal na média reservada. A orientação invertida de um componente aberto da capivara foi corrigida experimentalmente, sem alterar vértices/triângulos não orientados ou fechar buracos. As comparações finais usam oblíquas fora da projeção. Nenhuma variante aplicada à produção.

O protocolo seguinte foi executado antes de outra inferência: nove similaridades únicas ajustadas nas cardinais, com profundidade do centro livre e oblíquas reservadas, para os três personagens e as mesmas malhas. O gato TripoSR melhorou 17,6% contra o próprio encaixe frontal, com estabilidade nas oblíquas; ainda perdeu para o controle também reajustado. Capivara TripoSR melhorou 13,4% na média, com regressões por vista. Nenhum candidato aprovado. 333 testes Python e 32 JavaScript passaram.

Próxima investigação indicada nesta rodada: conferir transformação inversa dos recortes, escala/deslocamento e calibração da hipótese paralela primeiro no controle 3D conhecido; depois avaliar desenhos sem utilizar o mestre antigo como verdade. Não repetir deformações sem resolver identidade/visibilidade e coerência dos alvos. Triagem documental TripoSG informou requisito oficial de 8 GB, acima dos 6 GB locais; sem ensaio de offload naquele momento. Manter pendentes fechamento, candidata generalizável, nova entrada congelada e Godot. [Relatório com nove manifestos, fontes oficiais e imagens reais](ENQUADRAMENTO-E-CABECAS-FRONTAIS.md).

## E02/E04: restauração dos recortes e órbita compartilhada — 12/12/2026

O inverso da preparação legada foi validado nas 32 vistas: a repetição do recorte/centralização reproduziu RGBA idêntico. Nas quatro entradas não havia redimensionamento, somente translações independentes. Novos uploads passam a registrar tamanho do recorte preparado e matriz célula→referência, sem alterar pixels. Reduções de resolução futuras/legadas são marcadas como inversão fotométrica inexata.

Foram executados 32 ajustes em quatro malhas conhecidas, duas famílias de câmera verdadeiras, dois tratamentos do canvas e duas famílias ajustadas. Quatro cardinais ajustam uma órbita comum; quatro oblíquas medem previsão. Com a família correta e coordenadas restauradas, erro médio de posição de superfície conhecida de 0,64–1,72 px, abaixo de dois pixels em oito combinações. Geometria, eixos e centro são fornecidos; não se trata de geração neural melhorada.

Nos desenhos originais, oito ajustes comuns não superaram o contorno das câmeras anteriores por vista, que foram previamente ajustadas ao mestre. As correspondências assistidas continuam incompatíveis, com diferenças por família/caso. Nenhuma câmera adotada, nenhuma forma ou pintura alterada. O algoritmo funciona no controle conhecido, mas não resolve a combinação de mestre aproximado e desenhos sem câmera comprovada. Uma falha de serialização e uma importação de constante foram corrigidas e registradas. 337 testes Python passaram. [Relatório e evidência dos quatro objetos](RECORTES-E-CALIBRACAO-COMPARTILHADA.md).

Próximo eixo E01 indicado nesta etapa: testar outra arquitetura com offload sem alterar a geração padrão ou suas dependências, registrar custo/memória e comparar forma antes da pintura. Pontos inconsistentes não serão convertidos em alvos de novas deformações. E03/E05 continuam exigindo aparência coerente, candidata estável, entrada nova, topologia e Godot.

## E01: TripoSG e calibração equivalente — publicação de 15/12/2026

Quatro reconstruções com configuração congelada, iniciadas em 12/12: TripoSG, frente única, 50 passos, 2.048 tokens, seed 12345, extração 256 e FP16/autocast, sem redução ou filtragem. Offload e consultas em lotes de 4.096 permitiram execução nos 6 GB locais. Saídas fechadas com 219–488 mil triângulos, 116,5–120,1 s e pico Torch de cerca de 3.161 MiB. Uma falha Float/Half no piloto foi corrigida reaproveitando latentes; o protocolo final reexecutou as quatro classes uniformemente.

As câmeras anteriores, potencialmente favoráveis ao controle, recusaram os quatro candidatos. O protocolo secundário foi registrado antes de observar pontuações; quatro cardinais ajustam as mesmas famílias com o mesmo orçamento, e a escolha de família usa somente perda de treinamento. Oito ajustes novos concluíram. Nenhum candidato passou; o baú melhorou a média oblíqua em 10,3%, mas perdeu estabilidade nas cardinais. Não houve pintura dos novos mestres, substituição de controles ou integração na interface. [Relatório e comparações reais](TRIPOSG-E-CALIBRACAO-EQUIVALENTE.md).

Próxima hipótese E01/E03: um gerador com forma e aparência conjuntas no espaço 3D pode evitar parte da deriva de projeções independentes. Preparar ensaio isolado da implementação comunitária trellis.cpp/TRELLIS.2 com pesos fixados, preservação da saída nativa e redução de faces explicitamente desativada. A instalação portátil e a quantização não constituem prova de compatibilidade ou fidelidade; medir ambas antes de qualquer integração. Depois comparar classes, pintura sobre geometria congelada, transferência aos LODs, nova entrada e Godot. Meta ativa, sem rebaixar o objetivo ao sucesso de executar modelos.

## E01/E03: campo nativo, UV e comparação entre classes — 15/12/2026

Compatibilidade confirmada em seis execuções de trellis.cpp/TRELLIS.2, incluindo três pilotos e os demais controles com configuração uniforme. Perfil-base: 86,7–224,3 s, pico observado no dispositivo de 3.699–3.965 MiB, sem redução de faces. Quatro avaliações primárias e oito ajustes equivalentes de câmera recusaram a substituição dos mestres. Todas as saídas apresentaram arestas não manifold após união de posições exatas. O estudo não permite separar sozinho limitação de arquitetura, condicionamento frontal e implementação comunitária.

A pintura foi isolada do volume: mesma superfície final, campo e sampler, dois métodos UV a 1024. Xatlas reduziu em 64,7% o erro de representação do pescador contra Box UV, sem alterar triângulos. Não equivale a ganho sobre a produção, que já usa Xatlas, nem recupera detalhes ausentes no campo. Hipótese localizada validada; adoção geral recusada. 340 testes Python passaram. [Evidências completas](FORMA-APARENCIA-NATIVA-E-UV.md).

Sequência seguinte: validar pré-processamento/eixos/decodificação do port contra referência equivalente e investigar superfícies espúrias sem filtragem oportunista; explorar condicionamento multivista real nos controles 3D conhecidos; só então retornar aos desenhos e ao bake comum/transferência aos LODs. O CLI ensaiado recebe frente única, não as oito vistas. Qualquer adaptação deve reservar oblíquas para avaliação e medir preservação de acessórios. Continuam pendentes candidata com forma/aparência aprovadas, entrada nova congelada e conferência final Godot. Animações permanecem posteriores à qualidade estática.

Em 32 projeções pareadas, o plano indevido do gato e o achatamento do baú já aparecem antes do remesh. A próxima investigação concentra-se nas etapas até a decodificação. [Sobreposição das silhuetas e medidas](FORMA-APARENCIA-NATIVA-E-UV.md#comparação-direta-do-decodificador-com-o-glb).

A seleção entre duas sementes pela silhueta cardinal reduziu o erro oblíquo do gato experimental de 45,73 para 29,12 px, mas o mestre atual atingiu 4,79 px. A capivara regrediu ligeiramente. Nenhuma substituição aprovada. [Comparação das quatro classes](FORMA-APARENCIA-NATIVA-E-UV.md#regeneração-com-duas-sementes).

Em quatro controles 3D, a interpolação de posições para oito entradas piorou a precisão da superfície em todos os casos. O ajuste pelas oito silhuetas melhorou o contorno médio em três casos, com regressão de profundidade no baú. Nenhuma alteração no padrão. [Medições em 32 vistas reservadas](OITO-REFERENCIAS.md).

A correção local das bordas visíveis reduziu o erro de contorno e de posição da superfície nos 32 ângulos intermediários de malhas conhecidas. Nas pranchas originais o ganho foi pequeno e o baú regrediu. A variante segue experimental. [Comparações e limites](OITO-REFERENCIAS.md#correção-local-pela-silhueta-visível).

A compensação de escala e deslocamento antes da deformação piorou oito de oito médias nos controles conhecidos. A proteção experimental preservou a malha do baú ao detectar duas inversões persistentes. [Resultados por objeto](OITO-REFERENCIAS.md#compensação-de-enquadramento-antes-da-deformação).

A concordância entre vistas na grade 3D preservou a orientação das faces nas oito tentativas das pranchas. Sete médias de contorno melhoraram, mas 11 de 32 vistas individuais pioraram. A variante permanece experimental. [Cobertura e comparações](OITO-REFERENCIAS.md#concordância-entre-vistas).

A restrição por máscaras de cabeça reduziu o erro local em menos de 2%. As vistas reservadas contestaram de 13,9% a 34,6% dos vértices movidos. A variante foi recusada. [Avaliação de visibilidade e identidade](OITO-REFERENCIAS.md#visibilidade-e-identidade-da-cabeça).

A reprojeção revelou conflitos fora da silhueta em 86,2% das contestações do gato e 80,6% das da capivara. No pescador predominam os conflitos internos. Restringir a seleção ao centro das máscaras eliminou também pontos apoiados. [Mapa de conflitos](OITO-REFERENCIAS.md#conflitos-dentro-e-fora-do-objeto).

Ajustar a câmera pela parte inferior piorou o contorno da cabeça ou da tampa em 22 de 28 vistas. Em oito delas a melhora do objeto inteiro ocultou essa regressão. [Avaliação por região](OITO-REFERENCIAS.md#transferência-do-ajuste-de-câmera-entre-regiões).

A proteção simultânea das regiões superior e inferior selecionou 12 de 28 ajustes de câmera. Na diagonal direita da capivara o erro do olho caiu de 28,35 para 23,36 px. O erro residual e a falta de ganho facial consistente impediram a adoção. [Comparações e pontos individuais](OITO-REFERENCIAS.md#proteção-simultânea-de-duas-regiões).

### Pintura frontal localizada no LOD0

[Ensaio recusado](OITO-REFERENCIAS.md#projeção-frontal-dos-olhos) por regressão em quatro das seis diagonais. Próximo teste previsto para rastrear a origem lateral dos traços antes da fusão e verificar a contagem de marcas com a geometria fixa.

### Correspondência na superfície

[Remoção lateral recusada](OITO-REFERENCIAS.md#visibilidade-compartilhada-dos-olhos). A busca de posição comum encontrou erros de 16 a 21,1 px no gato e na capivara. Próxima hipótese em avaliação futura — comparar o encaixe com geometria livre e fixa nas mesmas câmeras, reservando diagonais para validação.

### Triangulação e visibilidade

[Duas deformações recusadas](OITO-REFERENCIAS.md#deformação-facial-por-triangulação). O ganho do gato não se repetiu na capivara. Próximo controle previsto para verificar a visibilidade do segundo olho em uma malha conhecida antes de repetir o ajuste facial.

### Controle de oclusão

[Validação por raios](OITO-REFERENCIAS.md#visibilidade-por-raios) concluída em 2.560 pontos projetados. As diagonais foram recalculadas. A seleção inicial frente e perfil ainda precisa de verificação independente nas bordas.

### Seleção de pontos e transferência do mestre

A [seleção por raios](OITO-REFERENCIAS.md#seleção-inicial-por-raios) confirmou a recusa da deformação. A [leitura por centro de texel](OITO-REFERENCIAS.md#transferência-pelo-centro-do-texel) foi adotada no módulo experimental após redução do erro contra o mestre em 96 pares. A próxima avaliação deve separar erros de pintura presentes no mestre das perdas ao transferir para cada LOD e comparar com a projeção por nível antes da validação externa.

### Emendas do mestre

[Seleção por vizinhança UV recusada](OITO-REFERENCIAS.md#emendas-no-mestre-por-vizinhança-uv). Os recortes mostram deslocamento da projeção além das transições de origem. Próxima hipótese — corrigir o registro entre a renderização e a imagem de entrada antes de selecionar a cor.

### Registro dos contornos

[Registro integral e restrito](OITO-REFERENCIAS.md#registro-da-referência-antes-da-pintura) avaliados sem promoção. O preenchimento recuperou 22.186 texels, com regressão no baú. Próxima hipótese — estimar a cor das regiões sem cobertura pela continuidade da superfície e bloquear a propagação entre componentes.

### Continuidade de pintura

[Três estratégias de preenchimento](OITO-REFERENCIAS.md#continuidade-da-superfície-e-vistas-adicionais) recusadas após regressão no baú. Próximo controle — avaliar a pintura em superfícies de cor conhecida, separando a perda por falta de observação do erro de alinhamento dos desenhos.

### Cores conhecidas

[Controle com padrão independente da reserva](OITO-REFERENCIAS.md#controle-de-pintura-com-câmeras-conhecidas) concluído. Centro do pixel mantido como opção experimental. A validação em objeto inédito deve separar o ensaio de câmeras conhecidas do fluxo de reconstrução e importação no Godot.

## Protocolo reservado da lanterna

[Reconstrução, pintura, topologia e Godot](LANTERNA.md) executados com protocolo congelado antes da inferência. Sete GLBs passaram no Godot. A variante foi recusada pelo ganho de 3,77% no LOD0 e pela topologia bruta do LOD2. O exportador atual fechou 15 de 15 malhas no controle separado. A alternativa preservou também a contagem de componentes em todos os níveis. Próxima comparação prevista sobre os cinco objetos de desenvolvimento com a mesma pintura e revisão dos detalhes finos. Uma nova prova independente será necessária para outra candidata.

### Preservação de detalhes em cinco objetos

[Comparação dos 30 GLBs pintados](DETALHES-LOD.md) concluída. O candidato geométrico melhorou profundidade e contorno nos 120 pares com o mestre, com aprovação estrutural no Godot. O erro de pintura frente às referências caiu em apenas 28 de 60 diagonais. Permanecem a prova independente do redutor e a melhoria da pintura de origem.

### Avaliação reservada da chaleira e integração

[Protocolo congelado e validação](CHALEIRA.md). O redutor passou nos três níveis e está disponível como opção de jogos. O Godot validou os 13 arquivos de estudo e mais três do pacote integrado. A pintura melhorou nesta entrada, mas continua fora do padrão pelo histórico das demais classes. A repetição com três sementes e a revisão das correspondências originais permanecem como verificações de generalização.

### Reconstrução de orelhas, cabelo e acessórios

[Estudo regional e validação no Godot](ORELHAS-ACESSORIOS.md). O ajuste por faixa e a conciliação de cor nas emendas estão disponíveis como opção de jogos. A próxima meta é separar a aba da faixa do chapéu e o cabelo da sombra, com máscaras por material e comparação da transição entre níveis. A validação deve incluir personagens sem chapéu, com cabelos claros e com orelhas parcialmente ocultas. Manter as verificações de contorno nas oito vistas e medir também a fidelidade das estampas em relação às referências.

### Materiais e oclusões parciais

[Separação da copa, faixa e aba](MATERIAIS.md). A etapa experimental cobre o chapéu com faixa contrastante e pequenas depressões radiais. Próximas verificações incluem transferir a segmentação entre níveis, medir o salto ao trocar de distância e validar outros chapéus reais. A extensão a cabelo, sombras e acessórios assimétricos exige novas evidências por componente. Manter um conjunto de referências inéditas e comparar a cor reprojetada com as vistas originais.

### Segmentação da superfície e fidelidade de cor

[Máscaras por material nos três níveis de jogo](SUPERFICIES.md). Os perfis laterais do gato e da capivara servem como verificação adicional da paleta dos olhos. O passo seguinte é testar personagens inéditos com cabelo claro, sem chapéu, roupas estampadas e iluminação assimétrica. Medir os contornos dos olhos contra anotações externas e a estabilidade espacial das máscaras durante a troca de nível. A simetria só deve recuperar falhas com apoio local.

### Auditoria da plataforma

[Exportações equivalentes, alinhamento lateral e perdas por vista](AUDITORIA-PINTURA.md). A prioridade passa a ser o perfil direito do pescador e a preservação de detalhes finos. Validar com referências inéditas antes de estender o segundo ajuste lateral a outras classes. Separar a posição dos traços, a nitidez e o erro de cor. O teste com mestre fixo não cobre a variação entre sementes da inferência.

## Projeção regional e validação de pintura

O [ensaio neural local](DETALHE-LOCAL.md) cobre máscaras, deformações regionais, vínculos de fragmentos e validação durante a animação. O próximo controle deve usar ilustrações inéditas com vistas reservadas, incluindo proporções fora dos dois exemplos sintéticos. A adoção no navegador depende de melhorias geométricas também nos personagens ilustrados.

O [acabamento por peças](ACABAMENTO-PECAS.md) implementa segmentação multivista, acabamento interno, geração seletiva de relevo, pintura regional e animação local. Para adoção na plataforma, falta validar pranchas inéditas, comparar erros por componente durante o movimento, eliminar fragmentos desconectados e combinar as trilhas locais com os esqueletos completos dos jogos.

O [estudo volumétrico](VOLUMES.md) separou regiões fechadas a partir da superfície existente. As próximas medições devem verificar a correspondência das máscaras laterais, a continuidade das superfícies internas, as ilhas desconectadas e a transferência da pintura. A reconstrução de geometria ausente requer validação independente do teste de remontagem.

O [ensaio geométrico por partes](GEOMETRIA-POR-PARTES.md) distingue deslocamentos da malha de alterações de textura. A próxima avaliação deve medir profundidade e contornos internos com máscaras locais, verificar as transições de nível em movimento e testar pranchas inéditas antes de ativar o recurso por padrão.

O [ensaio de nitidez adaptativa](NITIDEZ-ADAPTATIVA.md) registra a validação de pares de rodas, a proteção de regiões frontais e a segunda tentativa localizada. O critério para ativação por padrão exige comparação direta com a projeção anterior em cada nível, com controle dos erros de cor e de contornos em vistas oblíquas e pranchas inéditas.

A [avaliação por componente](PROJECAO-REGIONAL.md) cobre a seleção automática da textura, a integridade das malhas e a importação de cenas animadas. A próxima meta é medir a fidelidade em pranchas inéditas e ângulos intermediários, com avaliações separadas de olhos, focinho, acessórios e rodas. Comparar o contraste local com a referência para evitar halos e rejeitar ganhos globais que escondam duplicação de traços. Validar a geometria das regiões ocultas em um ensaio separado.
