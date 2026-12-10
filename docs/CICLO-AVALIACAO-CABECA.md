# Avaliação separada da cabeça — 10/12/2026

## Estado real

O ciclo de avaliação e tentativas locais está implementado como opção experimental. **A duplicação ainda não foi corrigida com segurança.** Nas referências da capivara, as cinco tentativas foram recusadas. Os controles originais da capivara, gato e pescador não foram modificados.

O avaliador combina máscaras previstas pelos modelos locais já utilizados, projeções, visibilidade por raios e métricas de imagens. Não é um modelo multimodal geral treinado para julgar anatomia ou reconhecer qualquer defeito. Reutiliza hipóteses locais; nenhuma imagem foi enviada a uma API de inferência.

## O ciclo implementado

1. Verifica o contrato das referências e das máscaras da cabeça. Cabeças ambíguas, faces decorativas do veículo e aparência fora do contrato exigem nova evidência.
2. Separa a avaliação de forma: renderiza a região candidata sem pintura e mede concordância com as máscaras. A comparação visual também mostra mestre cinza e LOD cinza nas mesmas câmeras.
3. Classifica a forma como inconclusiva, exigindo revisão, ou com falha forte de silhueta. Uma falha forte bloqueia a tentativa de pintura e registra a necessidade de reconstrução da geometria.
4. Avalia a pintura por diferenças de cor, bordas e componentes escuros candidatos a olhos. O contador é uma heurística estreita para olhos fechados; não conta semanticamente todas as cabeças/olhos.
5. Testa no máximo cinco variantes sobre a mesma geometria: duas projeções por vistas cardinais, duas limpezas por âncoras com proteção dos perfis e uma limpeza por contradição entre vistas.
6. Reavalia vistas em três quartos que não pintam as duas variantes cardinais. Frente e perfis também não podem piorar. Nenhuma tentativa substitui silenciosamente o modelo principal; um candidato que passe fica separado para revisão.

A máscara de uma região 3D também pode estar errada. Por isso a concordância de silhueta não comprova que a forma está correta, e `duplicate_volume_confirmed=false` significa ausência de confirmação automática, não uma contagem garantida de cabeças.

## Tentativas e resultados

Na capivara, as marcas candidatas nas vistas em três quartos passaram de 3/2 contra uma marca de referência em cada vista, no controle, para contagens diferentes conforme a variante. Esses números não devem ser tratados como olhos semanticamente confirmados.

| Estratégia | Observado | Decisão |
| --- | --- | --- |
| Apenas fontes cardinais, duas prioridades da frente | Melhorou a frente em uma variante, mas criou recortes e novas marcas em três quartos | Recusadas |
| Âncoras frontais amplas, ensaio inicial | Reduziu marcas em três quartos, mas apagou detalhes do perfil e afetou orelhas | Recusado; proteção revisada |
| Âncoras com faixa menor, máscaras e proteção dos perfis | Conservou os detalhes, mas quase não removeu as duplicações | Recusadas por falta de ganho suficiente |
| Contradição em duas vistas e nenhum suporte de referência | Alterou 345 texels; erro médio RGB reservado passou de 0,07141 para 0,07038, mas piorou a contagem de detalhes no perfil direito | Recusada |

O ensaio não relaxou os critérios para aprovar uma imagem visualmente melhor apenas na frente. A última variante melhora cerca de 1,4% na métrica RGB média reservada, abaixo da exigência de 3%, e também falha na proteção das marcas. Não há alegação de duplicação resolvida.

No gato, faltou uma máscara obrigatória e o detector existente também apresentava hipótese que englobava o carro. No pescador, barba e olhos abertos não satisfazem o contrato de marcas 2/1/1 usado para olhos fechados. Ambos produziram diagnóstico e abstenção, não apagamento automático de detalhes. São casos de desenvolvimento conhecidos, não um benchmark cego.

## Integração no produto

A opção **Avaliar forma e pintura da cabeça · experimental** exige modo prancha, textura UV, refinamento do rosto e refinamento regional. É desativada por padrão. O backend valida as dependências e anuncia a capacidade; o frontend não envia a opção a servidores antigos que não a anunciem.

O worker executa a avaliação após obter as malhas e registra a comparação em `diagnostics/head-quality/`. A pipeline disponibiliza as evidências na etapa de refinamento, e o relatório separa forma, pintura, tentativas, recusas e limites. Erros do avaliador opcional preservam a exportação e são registrados como avaliação indisponível.

A avaliação atual foi anexada ao job de revisão `cf282af0-1b92-48a2-a662-81a77c083314`; os três GLBs principais desse job permaneceram iguais. Tentativas recusadas não aparecem como modelos aprovados no comparador.

## O que ainda falta

- Corrigir a duplicação sem apagar detalhes válidos em outro ângulo.
- Melhorar a identificação da cabeça em cenas com personagens sobre veículos e separar face decorativa de personagem.
- Ajustar correspondências faciais e câmeras locais com validação geométrica independente, antes de insistir em misturar projeções.
- Implementar e validar uma nova reconstrução neural quando a forma falhar. O ciclo atual sinaliza essa ação, mas **não regenera automaticamente a geometria nem faz regeneração neural localizada da cabeça**.
- Avaliar um crítico semântico mais geral; cor, bordas e contagens de componentes são evidências parciais.

## Reprodução e evidências

`scripts/experiment_head_cycle.py JOB --output NOVA-PASTA` executa o ciclo sobre um controle preservado. Usa os artefatos locais da geração e não requer nova inferência neural de forma. `scripts/attach_head_quality_review.py` anexa um ensaio concluído a uma revisão isolada compatível.

Relatório numérico: `docs/experimentos/ciclo-cabeca-2026-12-10.json`. Imagens completas e malhas de tentativas ficam em `data/experiments/head-cycle-v4/`, fora do Git. Os recortes solicitados para explicar a pipeline foram publicados no README, gerados por `scripts/build_readme_images.py` a partir dos artefatos reais.

Validação: 159 testes Python e 29 JavaScript, verificação de sintaxe, execução real nos três modelos e comparação dos hashes dos controles. Esses testes verificam o ciclo e suas recusas; não comprovam que o problema visual foi resolvido.
