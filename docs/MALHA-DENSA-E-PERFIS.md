# Malha densa, otimização opcional e perfis de reconstrução

**Execução:** 11/12/2026 · **Controles:** pescador, gato, capivara e baú.

## Diagnóstico da imposição de low poly

O caminho de inferência do projeto não contém comando de estilo low poly nem recebe um orçamento de triângulos. TripoSR e Hunyuan estimam uma superfície a partir das imagens; resolução volumétrica, pesos, passos e pré-processamento influenciam o resultado. As malhas regionais desta rodada têm aproximadamente 417 mil a 558 mil triângulos antes da exportação para jogos.

A imposição estava **depois da reconstrução**: a exportação sempre reduzia o principal ao orçamento selecionado e criava dois LODs adicionais. A interface apresentava o produto como imagem para low poly e a troca de motor podia selecionar automaticamente o orçamento de 8.000 triângulos.

## Comportamento implementado

| Modo | Modelo principal | LODs reduzidos | Faces marcadas / substituição de rodas |
| --- | --- | --- | --- |
| Preservar malha densa — padrão | Mantém os triângulos reconstruídos, com UV ou cores | Não gerados | Não aplicadas |
| Otimizar para jogos — explícito | Reduz ao orçamento escolhido | Dois níveis adicionais | Opcionais, mediante seleção |

O modo padrão da API é `export_mode: "faithful"`; a interface utiliza o nome **Preservar malha densa**, sem prometer fidelidade anatômica. A opção `game` permite a redução posterior. O orçamento não participa da inferência e é ignorado na exportação densa. A resolução padrão da reconstrução passou para 256; a troca de motor não altera mais o orçamento escolhido.

A API rejeita faces marcadas, substituição geométrica de rodas e proteção de partes finas na redução quando o modo denso está ativo. A interface desabilita os controles incompatíveis e não envia suas seleções ocultas. A transferência de relevo para LODs fica disponível na interface de otimização. As aproximações usadas em diagnóstico/alinhamento não substituem o principal denso.

O pacote denso contém `model.glb`, `model-high.glb` e colisão separada. LODs antigos eventualmente presentes na pasta não entram no novo ZIP. A validação verifica o contrato de uma única malha principal, a igualdade da contagem de faces com a fonte e os GLBs atuais dentro do pacote. Exportações antigas não foram alteradas.

## Auditoria de preservação da geometria

Os quatro mestres congelados foram exportados com um orçamento de teste de apenas 100 triângulos. O novo modo ignorou esse orçamento:

| Controle | Triângulos do mestre | Triângulos exportados | Maior diferença de vértice |
| --- | ---: | ---: | ---: |
| Pescador | 224.166 | 224.166 | 0 m |
| Gato | 490.578 | 490.578 | 0 m |
| Capivara | 497.708 | 497.708 | 0 m |
| Baú | 373.196 | 373.196 | 0 m |

Essa auditoria usa geometria sem pintura e verifica os controles originais por hash. A colisão continua convexa e simplificada, exportada separadamente; não limita a geometria visual. [Medições e hashes](experimentos/faithful-export-2026-12-11.json).

Um teste real adicional aplicou UV de 1.024 × 1.024 px ao pescador completo, com quatro referências cardinais e câmeras preservadas. Foram mantidos os 224.166 triângulos, sem desvio de posição dos vértices exportados em relação ao mestre. O pacote foi validado; o bake/exportação levou 36,39 s nessa execução local. O volume foi reutilizado, sem nova inferência neural.

![Referência, geometria densa e a mesma geometria com pintura UV](images/regional-profiles/fisher-dense-uv.webp)

O teste utiliza projeção UV básica, sem correção facial ou substituição de rodas. As emendas e o desalinhamento visíveis permanecem limitações. Preservar geometria evita uma perda posterior, mas não corrige automaticamente a forma estimada ou a pintura. [Relatório do teste UV denso](experimentos/dense-uv-fisher-2026-12-11.json).

## Comparação regional: Turbo e Standard

O estudo de reconstrução continuou com três inferências novas de Hunyuan3D-2mv Standard. Os recortes, máscaras, escala comum, seed, resolução 256, câmeras e orçamento de ajuste de posição/escala foram mantidos. As quatro cardinais condicionam o pescador; gato e capivara usam frente e laterais, sem traseira inventada. O baú se abstém desse ensaio facial, embora participe da auditoria de exportação.

Turbo utiliza oito passos; Standard utiliza outros pesos e 30 passos. São **perfis da mesma família**, não uma arquitetura independente ou ablação isolada do número de passos. Os resultados Turbo foram reutilizados das inferências regionais anteriores, com hashes dos recortes conferidos. Ambos usam a mesma limpeza de fragmentos; nenhuma redução para jogos participa deste ensaio.

| Região | Erro médio de contorno reservado: Turbo → Standard | Triângulos: Turbo → Standard | Resultado |
| --- | ---: | ---: | --- |
| Pescador | 6,145 → 6,094 px | 417.134 → 421.864 | Ganho médio de 0,8%; instabilidade entre vistas |
| Gato | 6,917 → 6,868 px | 557.916 → 553.088 | Ganho médio de 0,7%; instabilidade e suporte incompleto |
| Capivara | 10,989 → 10,106 px | 541.504 → 491.026 | Ganho médio de 8,0%; instabilidade e perda de suporte a componentes |

O suporte aos centros de componentes da capivara caiu de 13/13 para 11/13 observações. No gato permaneceu 5/6; no pescador, 6/6. Esses totais são observações por vista, não contagem de peças únicas ou nota de fidelidade. Nenhum perfil passou no conjunto de critérios para substituir o mestre.

![Pescador: referência, região do mestre, Turbo e Standard](images/regional-profiles/fisher-mobile.webp)

[Pescador nas quatro oblíquas](images/regional-profiles/fisher.webp) · [Gato](images/regional-profiles/cat.webp) · [Capivara](images/regional-profiles/capy.webp).

As correspondências assistidas de olhos/nariz também foram avaliadas em aproximações de superfície de até 8.000 faces. A mediana das âncoras reservadas mudou de 8,030 para 8,504 px no pescador, 13,072 para 13,289 px no gato e 16,616 para 15,889 px na capivara. Gato forneceu apenas 4/6 previsões de superfície em ambos os perfis; as demais ficaram ausentes, sem erro artificialmente zero. Nenhuma trilha cumpriu conjuntamente consistência livre e visibilidade. Esses diagnósticos não detectam o relevo real do olho/nariz nem isolam erro da malha de contradições entre desenhos/câmeras.

Faces degeneradas foram removidas somente dessas aproximações diagnósticas, quando necessário para evitar distâncias não finitas. As malhas densas comparadas e exportadas não receberam essa modificação.

As inferências Standard levaram 215,27/179,45/178,11 s no pescador/gato/capivara, incluindo carregamento, geração e limpeza. Picos alocados PyTorch: aproximadamente 2.893/2.763/2.763 MiB, sem incluir toda a memória do driver. Os tempos foram medidos durante atividades de desenvolvimento em paralelo; não constituem benchmark isolado de velocidade.

## Decisões e limites

**Adotado:** preservação da malha densa por padrão; redução e estilização por faces marcadas somente mediante escolha explícita de otimização.

**Não adotado:** troca automática do perfil Turbo pelo Standard. O ganho médio não preservou todos os componentes e vistas. Nenhuma cabeça regional foi montada no corpo. Pintura coerente, proporções e duplicações faciais continuam pendentes.

Resolução volumétrica e limpeza de pequenos fragmentos são etapas distintas da redução para jogos. Seus efeitos sobre detalhes não foram isolados nesta comparação. Mais triângulos ou passos não garantem recuperar informação ausente nos pixels ou resolver referências contraditórias. A próxima investigação deve comparar outra arquitetura, quando viável, e separar esses fatores sob controles equivalentes. Os casos continuam conhecidos de desenvolvimento, sem validação em um conjunto inédito.

## Reprodução e validação

```powershell
./.venv/Scripts/python.exe scripts/audit_faithful_export.py --output data/experiments/NOVA-AUDITORIA-DENSA
./.venv/Scripts/python.exe scripts/smoke_dense_uv.py --output data/experiments/NOVO-TESTE-UV-DENSO
./.venv/Scripts/python.exe scripts/experiment_regional_head.py --output data/experiments/NOVO-PERFIL-STANDARD --bundles data/experiments/head-bundles-v1 --variant standard --steps 30
./.venv/Scripts/python.exe scripts/publish_regional_profiles.py --standard data/experiments/NOVO-PERFIL-STANDARD --turbo data/experiments/regional-bundle-v3 --export-audit data/experiments/NOVA-AUDITORIA-DENSA --dense-uv data/experiments/NOVO-TESTE-UV-DENSO
```

Exige controles locais, máscaras e pesos preparados. [Relatórios de perfis e hashes](experimentos/regional-profiles-2026-12-11.json) · [Procedência das cinco imagens](images/regional-profiles/sources.json).

**Validação:** 297 testes Python e 32 JavaScript aprovados; verificação sintática JavaScript aprovada. Os testes incluem preservação de componentes desconectados, ausência de chamadas ao redutor, UV denso real, pacote sem LODs antigos, validação da API e bloqueio de opções ocultas na interface. A única advertência da suíte Python é de depreciação de uma dependência Starlette.
