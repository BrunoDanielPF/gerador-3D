# Pintura neural local: execução concluída, qualidade ainda recusada

Em 10/12/2026 foram concluídos dois ensaios Hunyuan Paint na RTX 3050 Laptop de 6 GB. A dependência nativa ausente deixou de impedir o experimento: um adaptador OpenGL isolado fornece os mapas de normais/posição e a rasterização para o bake. **Esta configuração não superou a pintura atual e não foi promovida ao gerador padrão.**

## Preparação geométrica

Linha superior: normais da superfície; inferior: posição 3D. As cores codificam orientação/coordenadas, não a pintura final. Frente, lados, traseira, topo e base vieram do mesmo GLB, sem reconstruir ou reduzir a malha.

![Mapas reais usados pelo modelo](images/neural-paint/normals-position.webp)

O adaptador usa IDs de triângulos, profundidade e coordenadas baricêntricas. Os testes conferem oclusão, fundo vazio, orientação vertical e interpolação em perspectiva contra cálculo analítico, com tolerância de 2e-6 nos pontos testados. Diferenças de recorte nas bordas e desempate de profundidade em relação ao rasterizador CUDA nativo ainda são possíveis. Não há comparação bit a bit com esse backend, suporte a gradientes ou a depth-prior. A substituição temporária do import é restaurada após construir o renderizador; o uso fica restrito ao worker experimental.

## Compatibilidade resolvida

- Os pesos Safetensors disponíveis têm camadas IP-adapter extras incompatíveis com a arquitetura vendorizada. A tentativa estrita foi recusada; nenhuma camada foi descartada. Foi usado o binário oficial compatível, com SHA256 conferido.
- O carregamento explícito dos componentes evita o import genérico `modules` da configuração publicada.
- Offload camada a camada falhou porque essa pipeline lê parâmetros diretamente fora de `forward()`. Offload por componente concluiu a pintura; a etapa de remoção de iluminação usa offload sequencial.
- A geração usa CUDA explicitamente para o gerador aleatório. Nenhuma alteração foi feita no checkout vendorizado nem no fluxo padrão.

Pesos fixados em `tencent/Hunyuan3D-2`, revisão `9cd649ba6913f7a852e3286bad86bfa9a2d83dcf`; UNet binário SHA256 `24e7f1aea8a7c94cee627eb06f5265f19eeff4e19568636c5eaef050cc19ba3d`. Ambiente: diffusers 0.35.1, transformers 4.56.2, accelerate 1.10.1. A pipeline Turbo nativa solicita 30 passos e executa dez atualizações no seu agendamento. Os avisos de compatibilidade desse agendamento permanecem uma variável a investigar antes de generalizar conclusões sobre o motor.

## Resultados na mesma geometria e UV

Entrada: capivara `58e682a2-907f-4925-98d4-373c755b190e`, GLB principal de 7.996 triângulos. Mapas de controle em 512 px, seis imagens geradas em 512 px e bake UV de 1.024 px. O controle usa projeção de quatro referências. A textura neural substitui apenas a imagem de albedo em uma cópia do GLB, preservando buffers, normais, tangentes e IDs de peças.

| Medida | Uma referência frontal | Quatro referências cardinais |
| --- | --- | --- |
| Geração das seis imagens, incluindo decodificação | 17,12 s | 21,64 s |
| Duração da execução local | 35,77 s | 153,61 s |
| Pico alocado PyTorch | 4.190,54 MiB | 4.303,24 MiB |
| Pico reservado PyTorch | 4.380 MiB | 4.560 MiB |
| Erro RGB médio do rosto em vistas reservadas | 0,09027 | 0,09117 |
| Distância de bordas do rosto | 4,28 px | 4,68 px |
| Decisão | Recusada | Recusada |

O controle tem erro RGB **0,07141** e distância de bordas **3,95 px**. Os dois ensaios pioraram também alguma contagem de marcas escuras candidatas a olhos. Essas contagens são heurísticas de aparência, não reconhecimento semântico garantido. As câmeras ficaram iguais entre controle/candidata; três quartos esquerdo/direito não condicionaram a nova pintura.

As durações totais **não são diretamente comparáveis**: a referência frontal já tratada foi reutilizada nos dois ensaios; o segundo executou ainda o tratamento de três referências adicionais. Download de pesos e tentativas de compatibilidade estão fora desses tempos. Os picos PyTorch não abrangem toda a VRAM: uma amostra do driver durante o ensaio com quatro referências indicou 4.879 MiB, sem alegação de pico total do driver.

Referência → projeção atual → pintura neural com quatro referências:

![Comparação real do rosto, tentativa recusada](images/neural-paint/multiref-head.webp)

A cor ficou mais uniforme em regiões, mas isso não demonstrou melhora global das emendas. Houve perda de estampas, alteração de tons e marcas faciais incorretas. A variante com quatro referências recuperou algumas divisões de cor na traseira, mas continuou sem preservar seus detalhes com fidelidade. O controle tem textura UV de 2.048 px contra 1.024 px neste piloto: essa diferença também pode afetar a nitidez, e falta uma ablação de resolução. Isso não demonstra que toda pintura neural seja inferior; demonstra a reprovação desta configuração neste caso conhecido de desenvolvimento.

## Revisão e próximos experimentos

Os GLBs estão separados na revisão `cf282af0-1b92-48a2-a662-81a77c083314`, em **Prévias e histórico**, com rótulo **Pintura neural ... · ensaio recusado**. Modelos finais e LODs foram preservados; ambos os candidatos podem ser navegados como diagnósticos. Não há opção nova de pintura neural no formulário público de geração.

Próximos ensaios: primeiro refazer o bake das mesmas vistas geradas em 2.048 px, isolando a resolução; depois preservar pixels observados, rosto e estampas da referência e usar a síntese neural somente em regiões de baixa confiança, com ajuste de paleta e verificação de emendas. Também faltam conferir o agendamento da pipeline e repetir candidatos promissores em gato/pescador/baú. Não se repetiu uma estratégia já recusada nesses outros modelos apenas para aumentar o número de testes. A duplicação e o alongamento da cabeça continuam pendentes.

## Reprodução e evidências

Prepare uma pasta local com os pesos oficiais fixados acima, incluindo o **UNet binário**, antes de executar:

```powershell
./.venv/Scripts/python.exe scripts/prepare_neural_paint_weights.py --source CAMINHO-DO-SNAPSHOT --output data/experiments/NOVA-PASTA-PESOS
./.venv/Scripts/python.exe scripts/experiment_neural_paint.py --output data/experiments/NOVO-ENSAIO --weights data/experiments/NOVA-PASTA-PESOS --reference-roles front left back right
./.venv/Scripts/python.exe scripts/evaluate_neural_paint.py data/experiments/NOVO-ENSAIO
```

O script requer o controle local da capivara. `--reuse-delight` só aceita um tratamento frontal anterior com hashes correspondentes de modelo e referência; reutilização fica registrada. `--controls-only` confere somente o renderizador. Falhas são registradas e retornam código de saída não zero.

Relatórios: `experimentos/pintura-neural-2026-12-10.json`. Artefatos completos em `data/experiments/neural-paint-pilot-v5/` e `data/experiments/neural-paint-multiref-v1/`, fora do Git. A procedência das imagens recortadas está em `images/neural-paint/sources.json`. Código de avaliação mantém `full_visual_acceptance=false`; a triagem facial sozinha não aprova o objeto inteiro.

Validação: 172 testes Python e 30 JavaScript, verificação de sintaxe, dois GLBs neurais completos, preservação de geometria/UV e inspeção do GLB no navegador. Foi corrigida também a leitura UTF-8 dos scripts de revisão, com teste que protege nomes e rótulos em português.

A etapa seguinte concluiu a ablação em 2.048 px e os ensaios de composição protegida, além de testar o pescador. Veja [novas medidas e limitações](BAKE-2K-E-COMPOSICAO.md).
