# Comparação de motores de geometria

Este ciclo mantém a imagem da capivara com carro e avalia formas sem textura, com orçamento de triângulos igual entre motores. A comparação da aparência do ciclo anterior não prova qualidade geométrica.

## Configuração reproduzível

- TripoSR: fonte fixada no commit `107cefdc244c39106fa830359024f6a2f1c78871`; pesos `5b521936b01fbe1890f6f9baed0254ab6351c04a`.
- Hunyuan3D-2mini Turbo: código `f8db63096c8282cb27354314d896feba5ba6ff8a`; pesos `f90a0f7df7d5e6f71109cf333f6a95a0ae3194a6`, subpasta `hunyuan3d-dit-v2-mini-turbo`.
- Hunyuan: seed 12345, cinco passos, resolução 256³, extração densa em blocos de 6.000 pontos e offload para CPU entre etapas.
- Hardware: RTX 3050 Laptop 6 GB. A geração de geometria isolada mediu 82 s após importações, com pico PyTorch de 2.468 MB.

## Tentativas e decisões

1. O helper de offload do upstream esperava `components`, atributo ausente na classe. O adaptador fornece o mapeamento dos três módulos, sem editar o código de terceiros.
2. A extração hierárquica falhou com uma lista de tensores vazia. A inspeção mostrou construção de coordenadas de refinamento usando tipo inteiro para escala fracionária. O experimento passou para o decodificador denso; não foi considerado um sucesso de qualidade antes de produzir uma malha válida.
3. O teste com extração densa completou, produzindo 766.556 triângulos. O resultado bruto está em `data/experiments/hunyuan-mini-turbo/`.
4. Ambos os motores foram comparados com 3.000 triângulos e depois com 8.000. No segundo teste, removeram-se componentes com menos de `max(40, total_de_faces × 0,001)` faces. Isso removeu 560 triângulos do TripoSR e 2.652 do Hunyuan. Essa regra não identifica semanticamente peças e pode remover detalhes pequenos.
5. A comparação a 8.000 mostrou formas de carro, rodas e chapéu mais definidas no Hunyuan. O resultado ainda apresenta irregularidades e não constitui reconstrução fiel das partes ocultas.

## Artefatos locais

- `data/experiments/comparacao-geometria.png`: primeiro teste com 3.000 triângulos.
- `data/experiments/comparacao-geometria-8k.png`: teste com 8.000 e limpeza de fragmentos.
- Arquivos JSON correspondentes registram câmera, orçamento real e sobreposição de silhueta.
- `data/comparacao-refinamento.png`: comparação de aparência do ciclo anterior, com orçamento de 3.000 e textura.

No teste de 8.000, a sobreposição da silhueta foi 0,7860 no TripoSR e 0,8955 no Hunyuan. Cada câmera foi ajustada separadamente por silhueta; não há geometria real de referência. Portanto, esse valor não é uma medida de precisão 3D global. As quatro vistas neutras são parte obrigatória da análise visual.

O ajuste de câmera deste ciclo usa uma busca inicial mais ampla (`grid-v2`). Não compare diretamente os escores com os do ciclo de textura, que usava busca e peso de cor diferentes.

## Executar

```powershell
./instalar-experimento-hunyuan.ps1
./.venv/Scripts/python.exe scripts/benchmark_geometry.py data/models/<id-triposr>/reference.png data/experiments/hunyuan-mini-turbo --steps 5 --resolution 256
./.venv/Scripts/python.exe scripts/compare_geometry.py data/models/<id-triposr> data/experiments/hunyuan-mini-turbo --triangles 8000 --clean --output data/experiments/comparacao-geometria-8k.png
```

O motor também está exposto como opção experimental no gerador. Nesse fluxo, o TripoSR fornece uma estimativa de cores para as partes não observadas; o Hunyuan fornece a geometria, e a imagem original é projetada somente nas superfícies visíveis. Cores transferidas de uma reconstrução aproximada não são texturas reais das costas.

Os pesos e o código do Hunyuan têm licença própria Tencent Hunyuan 3D 2.0 Community; consulte `vendor/Hunyuan3D-2/LICENSE`. Os pesos não são incluídos nos pacotes de assets exportados.

## Fluxo combinado e regressões de aparência

O fluxo completo pela API gerou `data/models/42439902-4dd5-46b7-89f8-d5173b6ab893/`: 8.000 / 4.000 / 2.000 triângulos, em 118,1 s na etapa medida, pico PyTorch de 2.521 MB. A geometria Hunyuan isolada consumiu 77,4 s desse total.

A primeira combinação teve erro de cor de 0,0618, pior que os 0,0438 do TripoSR com UV. O teste foi registrado como resultado misto: volume e rosto mais definidos, mas manchas na frente do carro. Não foi declarado uma melhoria global.

Dois refinamentos usaram a geometria já salva, sem executar novamente o modelo neural:

| Etapa | Job | Erro RGB na vista da referência |
|---|---|---:|
| Hunyuan + UV inicial | `42439902-4dd5-46b7-89f8-d5173b6ab893` | 0,0618 |
| Visibilidade calculada na malha de cada LOD | `2ad1f9d1-f90e-45c3-b36e-66ab5a8e362b` | 0,0609 |
| Maior peso da referência em superfícies visíveis inclinadas | `f2fbb2f8-4681-4dac-8100-2c27ef680178` | 0,0301 |

A primeira correção evita classificar diferenças entre a malha densa e a simplificada como oclusões. A segunda preserva o detalhe projetado com peso completo quando a normal aponta suficientemente para a câmera (fade entre cossenos 0,05 e 0,30); backfaces e superfícies ocultas continuam rejeitadas. A última etapa levou 28,8 s **somente para refinamento e exportação de uma geometria reutilizada**, não para imagem → 3D completo.

A redução do erro de cor da versão final frente ao TripoSR + UV foi de 31,2% nessa vista. Cada motor foi alinhado à referência separadamente. A medida é dependente da projeção e não avalia a precisão 3D das costas ou a fidelidade global. A comparação visual continua mostrando defeitos nas extremidades, rodas e para-choque.

Artefatos finais: `data/experiments/progressao-hibrida-final.png` e o JSON correspondente. As tentativas intermediárias permanecem em `progressao-hibrida.png` e `progressao-hibrida-corrigida.png`.

Também foi corrigida a redução de colisão: a versão combinada inicial resultou em 1.120 faces mesmo após simplificação. O novo hull usa até 64 pontos extremos e é expandido para envolver o hull original; a versão final tem 124 triângulos. O teste verifica esse limite e o envolvimento da geometria.

Validação final: nove testes passaram; Godot 4.7.1 importou os GLBs de 8.000/4.000/2.000 triângulos com texturas e a colisão de 124 triângulos. Não foram testados FPS em aparelhos, rig ou exportação de um jogo.

Para repetir apenas o refinamento de um resultado com cache, use `scripts/retexture_cached.py <id-do-job> --name '<nome>'`. O script cria uma nova geração e preserva a anterior, além de registrar `geometry_reused_from` nos metadados.

Fontes: https://github.com/Tencent-Hunyuan/Hunyuan3D-2 e https://huggingface.co/tencent/Hunyuan3D-2mini
