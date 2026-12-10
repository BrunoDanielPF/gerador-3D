# Carroceria, estepe e histórico da pipeline — 10/12/2026

## Pipeline: causa e correção

A revisão `cf282af0-1b92-48a2-a662-81a77c083314` reutilizava o volume do controle, mas seu empacotador criava um diário vazio. Contornos, paleta, volume cinza e diagnósticos de alinhamento já estavam copiados no disco e não eram anunciados. O refinamento usava o identificador inválido `refinement`, enquanto a interface esperava `parts`; a exportação também não registrava separadamente a etapa `texture`. Não significava que o motor tinha pulado toda a análise original.

`ProcessJournal.reuse_previews` agora recupera evidências existentes e identifica sua origem. A interface diferencia **Reutilizada** de **Concluída**. O diário recusa nomes desconhecidos de etapas. A seleção de Volume 3D abre `process/volume.glb`, a superfície real sem pintura, e oferece a imagem de profundidade relativa; não abre o mestre já texturizado. Contornos mostra bordas e paleta preservadas. Refinamento mostra as máscaras e Texturas abre o candidato final. Arquivos ausentes continuam sem registro; nenhuma etapa fictícia é preenchida.

O script `restore_review_process.py` restaurou o job existente. O empacotador de revisões e o refinador de volumes em cache também foram corrigidos para novas execuções. As imagens JPG dos diagnósticos agora entram no ZIP junto com as prévias PNG/GLB.

## Carroceria: três variantes comparadas

Foi executado Grounding DINO local com contexto de carro, carroceria, portas, janelas, rodas, estepe e lanternas, seguido por SAM com pontos positivos nos painéis e negativos nos componentes excluídos. O filtro de cor desta experiência é específico para pintura quente; não é um classificador universal de carroceria. O detector isolado também produziu hipóteses de carroceria no pescador e no baú: confirmação contextual e abstenção continuam necessárias.

| Ensaio | Resultado observado | Decisão |
| --- | --- | --- |
| `body-v1` | Seleção confundia caixa de roda com veículo; sementes insuficientes | Corrigido filtro de rótulos; nenhum modelo alterado |
| `body-v2` | Máscaras locais aceitas, mas nenhuma amostra 3D com duas fontes válidas | Abstenção de pintura |
| `body-v3` | Cobriu também painéis alaranjados do para-choque; 6.847/1.213/280 texels elegíveis nos três LODs | Candidato recusado visualmente: degradou desenhos e não removeu as emendas grandes |

Os números são contagens de texels elegíveis, não porcentagens de qualidade. O candidato exige duas fontes visíveis, com máscaras de carroceria, sem sobreposição visível com estepe e com diferença máxima de 0,12 por canal RGB. Não preenche áreas ocultas nem altera geometria. Peças já identificadas e o volume candidato do pneu são protegidos. Mesmo assim, duas cores semelhantes podem concordar em uma posição errada e degradar um desenho: concordância de cor não substitui correspondência de elementos.

Gato, pescador e baú passaram pela mesma entrada e recusaram a aplicação específica da emenda com estepe. Os hashes dos três GLBs de cada controle permaneceram iguais. A rejeição protege esses modelos; não comprova ganho visual neles. Não há novo exemplo positivo independente de estepe nesta rodada.

## Diagnóstico e próximo teste

A comparação cinza/textura mostra um único volume de estepe, enquanto a pintura apresenta arcos adicionais nas superfícies vizinhas. Isso aponta para projeção duplicada e divergência entre referências/câmeras, além das limitações da forma; não há evidência para tratar o arco pintado como outra roda real.

A próxima hipótese deve alinhar componentes rígidos da carroceria — janela traseira, lanternas e bordas dos painéis — reservando uma vista para verificar o ajuste. O corpo e o estepe precisam de correspondências próprias. Depois, a pintura deve escolher uma fonte coerente por região e proteger os desenhos do para-choque; simplesmente promediar fontes foi insuficiente. O candidato `body-v3` fica fora do modelo exibido como resultado e do fluxo padrão.

## Evidências e validação

Arquivos locais: `data/experiments/body-v3/capy/body-masks.jpg`, `comparison-mobile.jpg`, `geometry-diagnosis.jpg`, `pipeline-restored.jpg` e `browser-gray-volume.jpg`. Os relatórios numéricos versionados estão em `docs/experimentos/carroceria-2026-12-10.json`. Imagens, uploads e GLBs permanecem fora do Git.

Suíte integrada: **149 testes Python e 26 JavaScript**, além de `npm run check`. Inspeção no navegador confirmou as sete etapas acessíveis, contornos/paleta e o volume cinza navegável, sem erros de console. O modelo final preservado continua com as limitações documentadas; os testes não demonstram fidelidade visual plena.

Para repetir: use `experiment_components.py --prompt ... --roles back back_left back_right` e `experiment_body_panels.py --help`, sempre com pastas novas. O segundo script verifica as referências do ensaio do estepe e não sobrescreve o controle.
