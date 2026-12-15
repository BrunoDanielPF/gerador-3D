# TripoSG local e comparação com calibração equivalente

Rodada publicada em **15/12/2026**, com inferências iniciadas em 12/12/2026. Foram executadas quatro reconstruções densas sob configuração uniforme, além de um piloto de compatibilidade. Os modelos e referências existentes foram preservados por hash. **Nenhuma substituição do motor padrão foi aprovada.**

## Arquitetura e execução

O adaptador de pesquisa utiliza [TripoSG](https://github.com/VAST-AI-Research/TripoSG), código `fc5c40990181e2a756c4e0b1c2f4d6b5202faf8c` e checkpoint `2c1c516d22d58db486a058d98d31bb6177344e06`. A frente RGBA de cada objeto é preparada com borda de 15%, composta sobre branco e enviada ao codificador nativo. O modelo recebe **uma referência**; os mestres de controle foram gerados anteriormente com quatro. É uma comparação prática de caminhos, não uma ablação isolada de arquitetura com informação idêntica.

Configuração congelada: seed 12345, 50 passos, 2.048 tokens, guidance 7, extração 256, consultas de 4.096 pontos e FP16 com autocast. Codificador, transformer e VAE ocupam a GPU em etapas, com offload para RAM. A extração utiliza o caminho hierárquico nativo e marching cubes na CPU, sem dependência DISO ou decoder flash. O adaptador preserva os arrays de superfície, sem redução, remoção de fragmentos ou pintura. A extração tem resolução finita; isso não é um orçamento de faces low poly.

As dependências adicionais são isoladas em `vendor/TripoSG/.deps`; o ambiente principal não foi atualizado. Código e pesos externos ficam fora do Git. O adaptador é acessível por scripts de pesquisa, sem nova opção na interface de produção.

## Falha de compatibilidade e recuperação

O primeiro piloto do pescador concluiu os 50 passos, mas a extração encontrou incompatibilidade Float/Half no decoder. O estado latente foi salvo no último passo: FP16, dimensões `1 × 2048 × 64`. A segunda tentativa corrigiu o contexto de precisão e reutilizou esse estado, sem executar novamente a difusão. Produziu uma malha fechada de 219.868 triângulos.

O código falho, hashes e relatório foram preservados. Para a comparação final, **os quatro objetos foram gerados novamente sob o mesmo contexto de precisão**, incluindo o pescador. O piloto recuperado não foi misturado aos resultados finais. Esse cuidado evita atribuir diferenças de precisão à classe do objeto.

## Custo e saída do protocolo uniforme

| Caso | Tempo | Pico alocado pelo Torch | Triângulos nativos | Superfície fechada |
| --- | ---: | ---: | ---: | --- |
| Pescador | 119,25 s | 3.159,60 MiB | 219.550 | Sim |
| Gato | 116,53 s | 3.160,59 MiB | 438.598 | Sim |
| Capivara | 116,84 s | 3.160,59 MiB | 487.662 | Sim |
| Baú | 120,14 s | 3.160,59 MiB | 345.528 | Sim |

A execução completou na RTX 3050 Laptop de 6 GB com offload. O pico da tabela mede alocações do Torch, não todo o consumo do dispositivo ou da RAM. A [documentação oficial](https://github.com/VAST-AI-Research/TripoSG#requirements) informa requisito de 8 GB; o ensaio demonstra esta adaptação local específica, sem qualificar qualquer configuração ou integração automática. Superfície fechada não certifica anatomia, ausência de autointerseções ou prontidão para animação.

## Protocolo 1: câmeras anteriores congeladas

A orientação Y-up/frente +Z foi conferida no piloto e fixada antes da avaliação das outras classes. Não houve seleção de yaw pelas oblíquas. Controle e candidato recebem o mesmo ajuste de similaridade 3D pelas quatro silhuetas cardinais; as quatro oblíquas avaliam a forma. As câmeras anteriores foram ajustadas ao mestre existente e podem favorecê-lo.

Erro médio de contorno nas oblíquas, após o ajuste compartilhado de posição; menor é melhor:

| Caso | Mestre atual | TripoSG | Decisão |
| --- | ---: | ---: | --- |
| Pescador | 5,287 px | 9,236 px | Recusado |
| Gato | 4,792 px | 12,805 px | Recusado |
| Capivara | 5,250 px | 8,050 px | Recusado |
| Baú | 3,739 px | 3,984 px | Recusado |

O critério exige ganho médio mínimo de 10% e 0,2 px, estabilidade das oito vistas, proteção da janela de cabeça quando disponível e superfície fechada. Nenhum caso passou. O baú não recebe intervenção ou validação facial inventada.

![Pescador: referência, mestre atual, controle reajustado e TripoSG](images/triposg-study/fisher-geometry.webp)

Demais objetos: [gato](images/triposg-study/cat-geometry.webp), [capivara](images/triposg-study/capy-geometry.webp), [baú](images/triposg-study/chest-geometry.webp).

### Detalhes faciais

Os recortes mostram características reconhecíveis, mas também limites: plano facial pouco definido no pescador, alteração de proporções no gato e focinho/nostrilos ainda aproximados na capivara. Esta é inspeção assistida das renderizações, não um detector automático validado de olhos ou boca. A malha cinza não inclui a aparência que eventualmente desenharia marcas planas na pele.

![Pescador: recortes reais de referência e das duas geometrias](images/triposg-study/fisher-head.webp)

[Gato](images/triposg-study/cat-head.webp) · [Capivara](images/triposg-study/capy-head.webp). Não houve nova pintura, apagamento de marcas ou correção confirmada da duplicação de olhos.

## Protocolo 2: mesmo orçamento de calibração por mestre

Uma avaliação secundária foi registrada antes de observar os resultados do primeiro benchmark. Ela utiliza o [protocolo de órbita compartilhada](RECORTES-E-CALIBRACAO-COMPARTILHADA.md): quatro cardinais ajustam distância/extensão, elevação e ponto principal comum. Eixos e centro da malha são fornecidos. Cada mestre recebe tentativas perspectiva e paralela, com dois inícios e até 900 avaliações por início. A família é escolhida pela menor perda **nas cardinais**, sem escolher pela pontuação reservada. Os ajustes do controle foram reutilizados somente após conferir hashes do algoritmo e entradas.

Erro médio de contorno nas quatro oblíquas das referências restauradas:

| Caso | Família escolhida: atual / TripoSG | Mestre atual | TripoSG |
| --- | --- | ---: | ---: |
| Pescador | Perspectiva / paralela | 7,585 px | 14,295 px |
| Gato | Perspectiva / paralela | 5,654 px | 16,637 px |
| Capivara | Perspectiva / paralela | 8,438 px | 11,539 px |
| Baú | Paralela / paralela | 10,599 px | 9,508 px |

O baú melhorou 10,3% na média oblíqua e manteve a estabilidade nessas quatro vistas. Entretanto, regrediu nas cardinais e não passou no critério das oito vistas. Os personagens continuaram piores. Os relatórios registram também os dois resultados de família por objeto, sem ocultar a hipótese não selecionada.

![Pescador: calibração por treinamento aplicada aos dois mestres](images/triposg-study/fisher-shared.webp)

[Gato](images/triposg-study/cat-shared.webp) · [Capivara](images/triposg-study/capy-shared.webp) · [Baú](images/triposg-study/chest-shared.webp).

## Decisão e continuação do estudo

O ensaio ampliou a capacidade local de comparar arquiteturas, mas **não demonstrou melhoria generalizável de fidelidade**. O hardware não impediu a execução desta configuração; esse fato não significa que todos os modelos caibam nos mesmos recursos. As falhas atuais também não podem ser atribuídas apenas ao orçamento de faces ou à GPU.

A pintura dos candidatos recusados não foi usada para esconder diferenças de volume. A hipótese seguinte deve comparar uma representação que produza forma e aparência coerentes no espaço 3D, preservando as entradas e os controles. A implementação comunitária [trellis.cpp](https://github.com/pwilkin/trellis.cpp), baseada em TRELLIS.2, foi identificada como candidata a ensaio isolado. A disponibilidade de um binário portátil e pesos quantizados não comprova execução ou qualidade nos 6 GB locais; ambas exigem teste. O preparador de experimento deve desativar explicitamente a redução padrão de faces e preservar a saída anterior ao pós-processamento.

A meta permanece ativa. Ainda são necessários: candidato estável nas imagens originais, avaliação de aparência sobre geometria congelada, teste final em entrada nova, conferência topológica e importação Godot. Nenhum desses requisitos é substituído pelo sucesso de executar uma arquitetura nova.

## Reprodução e validação

[Download de checkpoint fixado](../scripts/prefetch_triposg_control.py), [piloto e recuperação](../scripts/smoke_triposg_control.py), [benchmark uniforme](../scripts/benchmark_triposg.py), [calibração equivalente registrada](../scripts/audit_triposg_shared_cameras.py) e [publicação](../scripts/publish_triposg_study.py). Os diretórios de saída precisam ser novos; pesos e modelos completos não são versionados.

Relatórios curados: [geometria](experimentos/triposg-geometry-2026-12-15.json), [calibração](experimentos/triposg-shared-2026-12-15.json), [pilotos](experimentos/triposg-pilots-2026-12-15.json), [checkpoint](experimentos/triposg-checkpoint-2026-12-15.json). [Fontes das imagens](images/triposg-study/sources.json). A fonte do adaptador/driver da tentativa falha foi preservada como texto em `docs/experimentos/sources/`.

Validação: **337 testes Python aprovados**, quatro inferências completas e oito ajustes de câmera novos. A interface não foi modificada; 32 testes JavaScript e sintaxe passaram na etapa precedente. Não houve revisão no navegador ou exportação dos novos candidatos para Godot nesta rodada, pois eles não passaram nos critérios de forma.
