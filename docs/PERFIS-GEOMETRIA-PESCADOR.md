# Perfis de geometria: controle do pescador

Ensaio em 9 de dezembro de 2026, depois do primeiro teste Standard no gato.
O pescador é um caso de desenvolvimento, já usado em ajustes anteriores;
não é uma amostra inédita. O controle foi a reconstrução
`6763ba43-250c-4761-9c2d-e7c7f66817d6`, com a vara recuperada na preparação.

## Método

Foram mantidos os quatro recortes preparados, sua ordem, semente 12345 e
revisão dos pesos. Nenhuma pintura, correção de partes ou redução de
polígonos foi aplicada aos novos volumes. Os hashes dos recortes e as
medidas estão no [relatório numérico](experimentos/pescador-geometria-2026-12-09.json).

Um controle adicional Turbo 384 separa o efeito da extração mais densa do
efeito do perfil Standard, que usa outros pesos e 30 passos. Turbo usa
8 passos. A comparação Standard/Turbo 384 mantém a extração constante;
ela não separa isoladamente o efeito dos pesos do efeito dos passos.

| Perfil | Faces limpas | Tempo interno | Pico alocado PyTorch |
| --- | ---: | ---: | ---: |
| Turbo 256 anterior | 224.166 | 99,2 s | 2.514 MiB |
| Turbo 384 novo | 505.798 | 219,0 s | 2.514 MiB |
| Standard 384 novo | 526.392 | 336,0 s | 2.893 MiB |

Os novos ensaios usaram os pesos já em cache. O tempo total incluindo
exportações foi de 225,5 s e 342,2 s, respectivamente. As duas novas malhas
ficaram fechadas e orientadas. O pico do PyTorch não representa toda a
memória do driver e de outros processos gráficos.

## Observações

No Turbo, aumentar a extração para 384 quase não alterou a forma. No
Standard, rosto, bolsos e transições entre pernas/colete ficaram mais
definidos em alguns ângulos. Também houve alteração de proporções e
larguras; não é uma melhora uniforme. A vara foi mantida nos dois perfis.

Além das renderizações com luz e câmeras iguais, foi medido o encaixe dos
contornos nas quatro referências preparadas. Os três volumes receberam a
mesma transformação; os candidatos não tiveram câmeras reajustadas.

| Perfil | IoU média nas quatro vistas |
| --- | ---: |
| Turbo 256 | 0,8719 |
| Turbo 384 | 0,8722 |
| Standard 384 | 0,8591 |

IoU é sobreposição de máscaras, não uma nota geral de qualidade. Não
mede detalhes internos, profundidade ou pintura. As câmeras foram ajustadas
ao controle original, o que favorece esse controle; a medição verifica o
encaixe sem recalibrar, não prova superioridade intrínseca do Turbo. A
maior regressão do Standard foi na lateral esquerda neste protocolo.

## Decisão e próxima etapa

O Standard permanece experimental; o padrão não mudou. A próxima etapa é
comparar também a capivara e verificar proporções/câmeras, distinguindo
mudanças de enquadramento de deformações da forma. Preservar relevo nos
LODs continua no plano, depois de validar o mestre. Não aplicar pintura
para disfarçar divergências da geometria.

Os scripts agora permitem repetir a inspeção sem relatórios privados ou
checkout opcional apenas para montar uma câmera:

```powershell
./.venv/Scripts/python.exe scripts/compare_dense_extraction.py data/experiments/dense-extraction-v2/fisher-turbo-384 data/experiments/dense-extraction-v2/fisher-standard-384 --output data/experiments/dense-extraction-v2/same-resolution
./.venv/Scripts/python.exe scripts/evaluate_dense_silhouettes.py data/models/6763ba43-250c-4761-9c2d-e7c7f66817d6 data/experiments/dense-extraction-v2/fisher-turbo-384 data/experiments/dense-extraction-v2/fisher-standard-384 --output data/experiments/dense-extraction-v2/silhouettes.json
```

Esses comandos requerem os dados locais correspondentes; os arquivos de
entrada e as malhas não são distribuídos no Git. `--cameras` aceita uma
lista JSON de duas câmeras para reproduzir uma comparação anterior.
`--output` preserva relatórios anteriores em diretórios separados.
