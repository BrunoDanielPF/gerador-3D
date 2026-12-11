# Proporções da cabeça e viabilidade da pintura neural

Ensaio de desenvolvimento de 10/12/2026. A escala comum melhorou parcialmente a cabeça da capivara, mas não generalizou. Foi disponibilizada como **prévia cinza separada**, sem trocar o modelo pintado nem o perfil padrão. A pintura neural ainda não executou: o teste de dependências encontrou um renderizador nativo ausente.

## Método

Cada caso recebeu duas inferências na RTX 3050 Laptop de 6 GB: preparação original das vistas e preparação com escala relativa comum. Mesmo Hunyuan3D-2mv Turbo, pesos `3a761b539b29fe4ff64714813aa9560fd66f5de0`, semente 12345, oito passos e extração 256. Sem pintura, redução ou correção de rodas. A escala comum usa as dimensões do objeto nas células originais, evitando que cada recorte preencha a entrada independentemente.

Frente, esquerda, traseira e direita condicionam a geração. As câmeras do controle ficaram fixas para ambas as variantes. A medida da cabeça compara as extremidades da silhueta numa faixa central da máscara prevista. **Não mede profundidade física, não reconhece toda a anatomia e não prova a causa do alongamento.**

São casos conhecidos de desenvolvimento, não um benchmark cego. Os critérios foram definidos durante este ensaio: três vistas válidas da cabeça, redução média de erro de 10%, nenhuma vista com aumento de erro maior que 5%, perda de IoU do objeto de no máximo 0,01 por vista, malha fechada e duração de no máximo 1,5 vez a do controle. Aprovação permite somente uma prévia separada, não significa aprovação visual completa.

## Qualidade

| Caso | Resultado | Decisão |
| --- | --- | --- |
| Capivara | Erro médio da faixa da cabeça: 6,30 → 5,62 px, redução de 10,9%. IoU do conjunto caiu nas quatro vistas, entre 0,31 e 0,93 ponto percentual. | Prévia separada; não promovida ao padrão |
| Gato | Frente/traseira com identificação ambígua da cabeça. Erro direito: 3,94 → 5,49 px; melhora esquerda não compensa. | Recusada |
| Pescador | Erro da cabeça nas quatro vistas válidas aumentou 6,5%; IoU frontal: 0,9152 → 0,8970. | Recusada |

Na capivara, a razão de largura projetada em relação à referência passou de 1,110 para 1,078 na esquerda e de 1,114 para 1,083 na direita. O ganho visual é discreto e o focinho continua alongado. O problema já aparece no volume denso, antes da redução e da pintura. As seis malhas são fechadas; controles preservados por hashes. Dados numéricos em `experimentos/escala-cabeca-2026-12-10.json`; imagens e GLBs locais em `data/experiments/shared-head-scale-v1/`.

## Eficiência

Capivara: 122,74 s no controle e 105,67 s na escala comum. Pescador: 92,28 s e 88,30 s. São execuções individuais, incluindo carregamento/exportação: aquecimento e cache impedem concluir uma aceleração demonstrada. Pico alocado PyTorch: **2.514,22 MiB**, reservado: 2.804 MiB, em todas as variantes. Isso não representa toda a VRAM do processo, contexto CUDA e visualização.

O candidato do gato registrou um intervalo anormal de 26.126,70 s. O valor bruto foi preservado e excluído das conclusões de desempenho. A repetição completa levou **98,11 s / 92,23 s**, com IoUs idênticos nas quatro vistas, o mesmo pico PyTorch e a mesma recusa por qualidade. O relatório da repetição fica em `data/experiments/shared-head-scale-cat-repeat/`. Foram oito inferências reais ao todo, incluindo esse novo par.

## Aplicação

O job de revisão `cf282af0-1b92-48a2-a662-81a77c083314` recebeu **Proporções · controle cinza** e **Proporções · escala comum (experimental)** em **Comparar referência e 3D**. A etapa de refinamento oferece a imagem da comparação. GLBs finais e LODs preservados. Inspeção real no navegador confirmou o carregamento da candidata.

`scripts/attach_shape_scale_review.py` recusa métricas reprovadas, jobs que não sejam revisões isoladas e referências incompatíveis. A pintura existente não deve ser copiada diretamente para a nova forma: são necessárias nova projeção/UV e outra avaliação.

## Pintura neural: resultado separado

Importar Hunyuan Paint funcionou; construir `MeshRender` falhou com `ModuleNotFoundError: No module named 'custom_rasterizer'`. Os compiladores `nvcc` e `cl` não estavam no PATH, o que não prova ausência de toda instalação em disco. Não foram baixados/carregados novos pesos. **Não houve inferência neural de pintura, comparação de qualidade nem medição de sua VRAM.** Ainda não sabemos se ela cabe nesta GPU.

Pré-teste reproduzível: `scripts/preflight_neural_paint.py`; resultado local em `data/experiments/neural-paint-v1/preflight.json`. Próxima etapa: preparar e validar o renderizador, executar com offload e comparar na mesma geometria. Mais uniformidade não pode compensar olhos/narinas/boca apagados ou estampas inventadas.

## Próximas verificações

1. Correspondências 3D e vistas oblíquas reservadas para separar erros de câmera, cabeça e focinho. Escala comum sozinha não deve ser aplicada a todos.
2. Máscaras do gato distinguindo personagem e decoração do carro, antes de ajustes locais.
3. Desbloqueio da pintura neural e medição de qualidade, duração e memória, mantendo forma/UV iguais no primeiro comparativo.
4. Combinação das estratégias somente depois de aprovação independente. Duplicação e emendas do estepe continuam pendentes.

Validação: **169 testes Python e 30 JavaScript**, sintaxe, inferências reais e inspeção no navegador. Os testes verificam medidas/recusas/interface; não certificam qualidade equivalente a serviços comerciais.

## Reprodução

```powershell
./.venv/Scripts/python.exe scripts/benchmark_shared_head_scale.py --output data/experiments/NOVA-PASTA
./.venv/Scripts/python.exe scripts/benchmark_shared_head_scale.py --output data/experiments/NOVA-PASTA --assess-existing
./.venv/Scripts/python.exe scripts/preflight_neural_paint.py --output data/experiments/NOVA-PASTA-PAINT/preflight.json
```

O primeiro comando requer os três controles locais indicados no script. Use pasta nova. Referências pessoais, modelos e pesos continuam fora do Git.
