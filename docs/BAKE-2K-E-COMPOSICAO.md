# Resolução, composição protegida e controle com pescador

Ensaios de desenvolvimento de 10/12/2026. Foram exportados **sete candidatos separados**: dois rebakes em 2.048 px, quatro composições conservadoras e uma nova pintura neural do pescador. Nenhum passou nos critérios de adoção. Controles e LODs principais foram preservados.

## Isolamento da resolução

As seis imagens neurais de cada ensaio anterior foram congeladas por SHA256. Só mudou o tamanho do atlas UV, de 1.024 para 2.048 px. Geometria, UVs, câmeras de avaliação e imagens geradas permaneceram iguais. Não houve nova inferência neural nesses dois rebakes.

| Capivara: erro RGB do rosto em três quartos reservados | 1.024 px | 2.048 px |
| --- | --- | --- |
| Uma referência | 0,09027 | 0,09013 |
| Quatro referências | 0,09117 | 0,09105 |
| Controle por projeção, já em 2.048 px | 0,07141 | 0,07141 |

O ganho da resolução foi pequeno e os critérios faciais continuaram reprovados. As distâncias de bordas em 2.048 px foram 4,42/4,57 px, contra 3,95 px no controle. Um atlas maior não recria detalhes ausentes nas imagens neurais de 512 px.

Cada rebake levou aproximadamente 13 s. Pico alocado PyTorch: 616,77 MiB; reservado: 794 MiB. Isso mede somente essa etapa, não a geração neural anterior ou toda a memória do driver.

## Composição que preserva a pintura observada

O novo estimador só atua em texels de cor estimada, sem observação aceita, fora das máscaras protegidas do rosto/rodas e próximos de âncoras concordantes. Cores de proveniência desconhecida são protegidas. Há margem de três pixels em torno das regiões observadas/protegidas e das bordas UV.

As âncoras devem pertencer à mesma região conectada de orientação e ID de peça, com normais compatíveis. São exigidos oito vizinhos e concordância de cor. Esses agrupamentos geométricos **não equivalem à identificação semântica de materiais**. A pintura neural precisa ter projeção válida e não pode introduzir uma marca que contradiga os vizinhos.

Foram comparadas duas estimativas na mesma área elegível:

- **Local:** mediana das cores observadas próximas.
- **Híbrida:** a mesma mediana, acrescida de 35% de uma pequena variação local da textura neural, após remover sua diferença de tom em relação às âncoras.

Ambas usam o mesmo filtro de contradição neural para manter a área de edição igual na comparação. Foram testados raios de 1% e 2% da maior dimensão da malha; os limites e critérios foram definidos nesta rodada de desenvolvimento, não num benchmark cego.

| Variante | Texels alterados | Redução do erro RGB nas quatro vistas reservadas |
| --- | --- | --- |
| Local, raio 1% | 4.918 | 0,0214% |
| Híbrida, raio 1% | 4.918 | 0,0215% |
| Local, raio 2% | 11.840 | 0,0450% |
| Híbrida, raio 2% | 11.840 | 0,0443% |

O maior teste alterou 0,486% dos 2.437.000 texels ocupados. Os pixels observados, protegidos e fora da área elegível permaneceram **exatamente iguais**. As medidas de aparência da cabeça também permaneceram iguais nos cinco ângulos conferidos. Isso preserva inclusive defeitos anteriores; não comprova que o rosto esteja correto.

A pintura neural não acrescentou ganho relevante em relação à mediana local. Todos os candidatos falharam no ganho mínimo de 0,5% e 0,0001 de erro RGB absoluto reservado. A triagem também exige ausência de regressão significativa em qualquer uma das oito vistas, proteção das marcas do rosto, fonte preservada e alguma edição real. Nenhum limite foi relaxado para aprovar o resultado.

Referência → controle congelado → composição → mapa de regiões. Verde indica observações preservadas, vermelho regiões protegidas e roxo texels editados:

![Comparação real da composição conservadora](images/protected-paint/capy-comparison.webp)

Esse mapa mostra uma limitação importante: muitas emendas visíveis estão em áreas já consideradas observadas. Preencher apenas lacunas não corrige uma projeção observada que veio da peça ou posição errada. O sinal de “observado” registra procedência, não garante correção semântica.

As quatro variantes foram produzidas em cerca de 13 s no mesmo processo, reutilizando a textura neural. O tempo nos relatórios é cumulativo até a exportação de cada variante. A memória GPU da composição não foi medida; valores do rebake anterior estão identificados como herdados, sem atribuí-los a esta etapa.

## Outro personagem: pescador

Foi gerado um GLB com quatro referências do pescador, bake em 2.048 px e os mesmos pesos neurais. A geração das seis imagens levou 21,94 s; a execução completa, incluindo tratamento das quatro referências, 214,70 s. Pico alocado PyTorch: 4.303,24 MiB; reservado: 4.560 MiB. O script agora permite escolher o controle local e a resolução, sem modificar o gerador padrão.

Na traseira em três quartos esquerda, o erro RGB do objeto caiu aproximadamente 13,9%. Porém, a média das quatro vistas reservadas piorou **2,41%**, e as métricas do rosto também pioraram: RGB 0,17515 → 0,21156; bordas 1,89 → 2,46 px. Candidato recusado.

![Referência, projeção e pintura neural do pescador](images/protected-paint/fisher-comparison.webp)

Essas medidas comparam a aparência da textura sem iluminação adicional. Não constituem avaliação completa de materiais PBR sob luz variável. As contagens de componentes escuros são heurísticas de aparência; não reconhecem semanticamente olhos abertos, barba ou anatomia. Os casos são conhecidos do desenvolvimento, e não demonstram generalização para imagens inéditas.

## O que foi integrado e o que falta

A avaliação agora cobre as **oito vistas**, incluindo as traseiras em três quartos. Os ensaios ficam em pastas separadas, com testes de preservação e imagens de comparação. Na revisão isolada da capivara, a composição e seu mapa 3D aparecem em **Prévias e histórico**, identificados como ensaio recusado. Nenhuma nova pintura foi aplicada ao padrão ou aos LODs entregues.

Próxima prioridade: separar observações confiáveis de observações conflitantes por componente, conferir correspondências geométricas entre vistas e corrigir a seleção da fonte nas emendas grandes. Recortes por componente devem ser avaliados antes de misturar novamente suas pinturas. Completar lacunas e aumentar o atlas sozinhos não resolveram o problema. Duplicação/alongamento da cabeça, estepe e animações permanecem pendentes.

## Reprodução

```powershell
./.venv/Scripts/python.exe scripts/rebake_neural_paint.py data/experiments/neural-paint-multiref-v1 --output data/experiments/NOVO-BAKE
./.venv/Scripts/python.exe scripts/experiment_protected_neural_completion.py data/experiments/NOVO-BAKE --output data/experiments/NOVA-COMPOSICAO
./.venv/Scripts/python.exe scripts/evaluate_neural_paint.py data/experiments/NOVA-COMPOSICAO/hybrid-02
```

Os comandos exigem os controles e artefatos locais. Dados e pesos não são enviados ao Git. Resultados compactados: `experimentos/bake-2k-composicao-2026-12-10.json`; procedência das imagens: `images/protected-paint/sources.json`. Os artefatos completos ficam em `data/experiments/neural-bake-2k-*`, `protected-neural-v1/` e `neural-paint-fisher-2k-v1/`.

Validação: **188 testes Python e 30 JavaScript**, sintaxe, sete GLBs avaliados e inspeção do diagnóstico no navegador. Os novos testes exercitam proteção, recusa de regressões, evidência ausente, vizinhança inadequada e valores inválidos.
