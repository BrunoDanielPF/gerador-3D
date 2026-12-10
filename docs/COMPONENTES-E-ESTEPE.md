# Componentes e pintura do estepe — 10/12/2026

A retomada preservou as alterações recentes de escala entre vistas, comparações oblíquas e finalização dos jobs. Os ensaios de [reconstrução lateral](RECONSTRUCAO-LATERAL.md) e [pintura em objetos adicionais](TESTE-CEGO-PINTURA.md) continuam experimentais. A suíte integrada passou em 146 testes Python e 25 JavaScript; a verificação de sintaxe JavaScript também passou.

## Resultado deste ciclo

Grounding DINO identifica candidatos e SAM segmenta o estepe nas três imagens traseiras. A confirmação exige contexto de veículo em duas imagens e um candidato sem ambiguidade em cada uma das três vistas. Detecções isoladas não comprovam identidade. O ajuste local das caixas não altera as câmeras globais nem a geometria.

A pintura distingue pneu, miolo frontal, região externa e incerteza. A banda do pneu aceita apenas fontes segmentadas; o desenho frontal original é preservado. Regiões incertas não são repintadas. Algumas cores da carroceria escondida são estimadas por vizinhos, e não recuperadas de observações. Uma variante que classificava todo ponto fora do estepe como carroceria foi recusada porque apagava a borda real do pneu.

O candidato final limpa parcialmente a banda, mas ainda apresenta emendas amplas na junção com a carroceria. `visual_accepted=false`: não foi promovido ao gerador padrão. A sobreposição das máscaras projetadas foi 0,922/0,865/0,801 nas três vistas; isso mede concordância com as máscaras, não fidelidade 3D nem qualidade global.

## Comparação e preservação dos dados

O controle atual é `58e682a2-907f-4925-98d4-373c755b190e`. A revisão navegável é `cf282af0-1b92-48a2-a662-81a77c083314`. O controle antigo `58586698-fe2e-4c0a-8507-299597fc7e84` não passa no fechamento da superfície e não é usado para validar o pacote final.

Os três LODs têm 7.996, 3.998 e 1.988 triângulos, são fechados e orientados e importaram no Godot. A substituição altera apenas a imagem de cor no GLB: posições, faces, UVs, normais, tangentes, `_PART_ID` e imagens de relevo foram comparados e permanecem idênticos ao controle. Exportar novamente pelo Trimesh descartava atributos de peças; a troca direta da textura evita essa regressão. O GLB principal cresceu de 5,93 para 8,28 MB porque mantém os bytes anteriores; otimizar esse empacotamento ainda é pendência.

As câmeras oblíquas adicionais entram apenas em `comparison_views`. O comparador permite alternar candidato e controle preservado. A opção sem relevo usa a mesma pintura candidata, removendo somente o mapa de normais. O tempo mostrado é de preparação da revisão, não de inferência neural.

## Outros modelos

Gato, pescador e baú recusaram a aplicação do refinamento do estepe; hashes confirmam que seus modelos e metadados não mudaram. Os 49 artefatos congelados do primeiro controle do baú também permanecem iguais. Isso verifica proteção contra aplicação indevida, não prova sucesso visual em novos estepes.

No pescador, os centros das duas botas foram associados usando duas vistas, reservando uma terceira para validação. Os erros na vista reservada foram 2,28 e 6,73 pixels em imagens de 512 px, média 4,51 px. São correspondências de componentes, não uma calibração global aprovada nem novas peças prontas para animação. Os casos conhecidos continuam sendo controles de desenvolvimento; falta um exemplo positivo independente de estepe.

## Reprodução local

Use pastas novas para cada ensaio. Os scripts `experiment_components.py`, `experiment_boot_components.py` e `experiment_spare_component_paint.py` documentam os parâmetros em `--help`. `create_spare_review_job.py` cria uma revisão separada, valida os LODs e mantém o controle intacto. Relatórios numéricos desta rodada estão em `docs/experimentos/componentes-2026-12-10-*`; imagens e modelos ficam em `data/experiments/spare-component-v8/`, fora do Git.

## Próxima etapa

1. Confirmar também a carroceria por observações próprias; ausência de estepe não basta para autorizar pintura.
2. Separar erros de projeção, oclusão e geometria na junção, com comparações nas duas traseiras oblíquas.
3. Validar outro objeto positivo, mantendo gato, pescador e baú como controles de regressão.
4. Só promover o refinamento após redução consistente das emendas. Peças móveis e animações continuam para uma etapa futura.
