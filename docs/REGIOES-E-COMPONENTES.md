# Cabeça, componentes e validação regional — 11/12/2026

**Avanço desta rodada:** a entrada experimental distingue o núcleo do rosto de uma hipótese de cabeça com orelhas, chapéu e fruta. Componentes detectados e segmentados voltaram à reconstrução da capivara. **Nenhuma cabeça foi aprovada para substituir o mestre**, porque o encaixe e a estabilidade entre vistas ainda falham. A pintura não foi alterada nesta rodada.

## O problema corrigido no experimento

As máscaras anteriores foram preparadas para o rosto, com exclusões de acessórios. Usá-las como entrada de uma cabeça completa retirava informação antes da inferência. Agora o experimento exige `--bundles`, com intenção explícita `head_core/ear/hat/fruit`; estudos antigos de núcleo facial exigem `--allow-face-core-study`.

Grounding DINO propõe componentes no entorno da cabeça, SAM segmenta cada hipótese e a união respeita a transparência original. Tamanho, posição relativa, confiança e duplicatas são conferidos. Falha de segmentação de um componente positivo impede aceitar aquela união. Cachecol e vara ficam fora da união positiva. Nada disso certifica identidade semântica: houve confusões de fruta com chapéu e falsas hipóteses de vara nos animais.

O pescador ilustra a diferença entre **máscaras de entrada**, em verde; estas imagens não são renders 3D:

![Pescador: núcleo anterior e candidata incluindo chapéu](images/head-bundles/fisher-mask-front.webp)

No gato, a vista frontal usa a seleção compacta do personagem acima do veículo, apoiada pelas outras vistas, em vez da hipótese que abrangia o carro. Essa alternativa só é habilitada para o perfil com reconstrução de rodas registrada. Não é um reconhecedor universal de personagens.

![Gato: correção da região de entrada](images/head-bundles/cat-mask-front.webp)

## Quatro controles e três novas inferências

Detector/SAM foram executados nas oito vistas dos quatro controles. Foram aceitas máscaras candidatas em 8/8 vistas do pescador, 5/8 do gato, 7/8 da capivara e 0/8 do baú. A ausência de vistas posteriores válidas não foi preenchida com imagens inventadas.

Hunyuan3D-2mv Turbo foi executado com resolução 256, oito passos e escala comum dos recortes. O pescador usou quatro cardinais; gato e capivara, frente e duas laterais. As demais vistas disponíveis ficaram fora do condicionamento e do ajuste regional. As câmeras E00 são fixas, mas foram preparadas previamente com o objeto completo; não equivalem a calibração independente ou verdade física.

| Caso | Inferência nova | Pico alocado PyTorch | Contorno reservado: controle → candidata | Decisão |
| --- | ---: | ---: | ---: | --- |
| Pescador | 98,12 s | 2.514 MiB | 5,793 → 6,145 px | Piora média; recusado |
| Gato | 84,36 s | 2.451 MiB | 6,600 → 6,917 px | Piora e componente sem suporte; recusado |
| Capivara | 84,06 s | 2.451 MiB | 12,260 → 10,989 px | −10,4% na média, mas regressões por vista; recusado |
| Baú | Não executada | — | Não aplicável | Nenhuma região facial aceita |

Tempos incluem carregamento, geração, limpeza e exportação bruta desta execução local. Memória alocada PyTorch não inclui toda a VRAM usada pelo driver. São **três** novas inferências em `regional-bundle-v1`; as avaliações v2/v3 reutilizaram exatamente as mesmas malhas brutas e verificaram os hashes dos recortes. Não foram nove gerações.

O controle superior contínuo e a candidata recebem o mesmo orçamento de translação/escala uniforme, ajustado somente pelas cardinais disponíveis. Os contornos desta tabela usam as novas máscaras; **não comparar esses valores diretamente com os números da rodada facial anterior**, cujos alvos eram diferentes.

## Verificar componentes além do contorno

O filtro regional agora exige suporte de silhueta em pelo menos 90% dos centros de componentes observados, com evidência em pelo menos duas vistas reservadas. A tolerância é uma dilatação de um pixel no render de 512 px. O teste é necessário, mas limitado: uma superfície genérica pode cobrir o centro de uma orelha sem reconstruí-la corretamente. Ele não detecta sozinho olhos duplicados nem comprova forma, textura ou anatomia.

| Caso | Controle mestre | Regional facial anterior | Nova regional com componentes |
| --- | ---: | ---: | ---: |
| Pescador | 6/6 | 6/6 | 6/6 |
| Gato | 6/6 | Não havia candidata válida | 5/6 |
| Capivara | 11/13 | 2/13 | 13/13 |

Os totais são observações por vista, incluindo hipóteses sobrepostas; não são contagem de peças únicas nem porcentagem de fidelidade. As três variantes de cada caso foram renderizadas nas mesmas câmeras e avaliadas contra as mesmas observações atuais. O gate combina presença, contorno, estabilidade e validade da malha; a revisão visual permanece necessária. Nenhuma candidata passou pelo conjunto de critérios.

## Comparações reais

O pescador continua como exemplo principal. O chapéu aparece, mas forma do rosto e encaixe continuam diferentes da referência. A candidata anterior tinha geometria extra sob o queixo; a nova ainda não resolve o conjunto.

![Pescador: entrada, mestre, regional anterior e nova candidata](images/head-bundles/fisher-mobile.webp)

[Pescador nas quatro oblíquas](images/head-bundles/fisher-3d.webp).

Na capivara, a regional anterior perdeu orelhas e fruta; a nova volta a mostrá-las. O focinho ainda está deformado e a traseira da região permanece pouco fiel. Esse ganho de completude não demonstra superioridade sobre o mestre completo atual.

![Capivara: componentes voltaram, mas a forma permanece insuficiente](images/head-bundles/capy-mobile.webp)

[Capivara nas quatro oblíquas](images/head-bundles/capy-3d.webp). No gato há perda de relevo de marcas e instabilidade de silhueta:

![Gato: entrada, controle e candidata recusada](images/head-bundles/cat-3d.webp)

![Baú como controle sem hipótese facial aceita](images/head-bundles/chest-negative-control.webp)

As pranchas 3D usam um recorte quadrado comum por linha, abrangendo a união da referência e de todos os renders, sem esticar proporções. Os recortes móveis reorganizam somente a primeira oblíqua. A segmentação foi executada antes de uma correção exclusivamente visual de proporção da prancha; as imagens publicadas foram reconstruídas dos arquivos congelados, sem repetir ou modificar as máscaras.

## Próxima decisão técnica

1. Confirmar correspondências internas de olho, nariz/focinho e borda da cabeça, com identidade e abstenção. Usar um piloto assistido E04 para separar falha do detector de falha do ajuste E02. Medir erro de reprojeção nas oblíquas sem ajustá-las.
2. Testar ajuste regional limitado por esses pontos e por silhueta, preservando os componentes e a superfície externa. Avaliar ganho de forma antes de montar qualquer cabeça no corpo. Cobrir um centro não será critério suficiente de fidelidade.
3. Se mesmo correspondências confirmadas não permitirem um ganho estável, comparar outro motor em E01. Esta rodada não compara motores nem demonstra um teto da GPU.
4. Retomar aparência coerente no mestre em E03 após validar o encaixe, protegendo a identidade das peças e marcas. E05 ainda deve corrigir os contatos não manifold dos LODs menores do gato; animação continua futura.

## Reprodução e evidência

```powershell
./.venv/Scripts/python.exe scripts/experiment_head_bundles.py --output data/experiments/NOVOS-BUNDLES
./.venv/Scripts/python.exe scripts/experiment_regional_head.py --output data/experiments/NOVAS-REGIONAIS --bundles data/experiments/NOVOS-BUNDLES
./.venv/Scripts/python.exe scripts/audit_head_bundles.py --bundles data/experiments/NOVOS-BUNDLES --candidates data/experiments/NOVAS-REGIONAIS --legacy data/experiments/regional-head-v3 --output data/experiments/NOVA-AUDITORIA-BUNDLES
./.venv/Scripts/python.exe scripts/publish_head_bundles.py --audit data/experiments/NOVA-AUDITORIA-BUNDLES --bundles data/experiments/NOVOS-BUNDLES
```

Exige pesos locais, controles congelados E00 e os artefatos regionais anteriores para comparação. Os arquivos grandes permanecem fora do Git. Para repetir apenas a avaliação, adicionar `--reuse-generated` apontando para a execução com exatamente os mesmos recortes; hashes diferentes são recusados.

[Relatórios dos quatro casos, máscaras, modelos e hashes](experimentos/head-bundles-2026-12-11.json); [procedência das 12 imagens](images/head-bundles/sources.json). Os mestres, LODs e texturas originais foram verificados e preservados. São casos conhecidos de desenvolvimento, sem prova de generalização a um conjunto inédito.

**Validação: 271 testes Python e 30 JavaScript passaram.** Foram testados omissão de componentes, união restrita ao objeto, duplicatas, intenção da região, deriva de fontes/máscaras e necessidade de evidência em duas vistas. A única advertência Python é de depreciação do alias `BlockingPortal` na dependência Starlette.
