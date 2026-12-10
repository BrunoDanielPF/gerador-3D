# Controle independente: baú multivista

Registro de 10 de dezembro de 2026. O primeiro processamento do baú foi
preservado antes de modificar o código para esse caso. As iterações seguintes
passam a ser desenvolvimento/regressão; o baú não permanece um teste inédito
depois de orientar ajustes. O conjunto de treinamento do modelo base não é
conhecido: independência aqui se refere aos ajustes locais do aplicativo.

## Controle preservado

- Commit de origem: `6ecaca42b0f1291a1ec4ad735b4c96d2963c4dd8`.
- Job: `630f90a3-83a6-4992-b98c-d01083867cea`.
- SHA-256 da prancha original:
  `7cec919c30a427a7e91376fb43ab0d9b8a5f9b5e8af1a9d61ef7a726b4911019`.
- Hunyuan multivista Turbo, 8 passos, octree 256, semente 12345,
  orçamento 8.000 faces, textura 2.048, dimensão 2 m.
- 373.196 faces antes da redução; LODs 7.998 / 4.000 / 2.000.
- 126,7 s no ambiente local registrado no README; pico observado 2.514 MiB.
- 49 artefatos congelados foram novamente conferidos por SHA-256, sem mudanças.

O refinamento de cabeça recusou a hipótese de que o objeto inteiro fosse
uma cabeça. Não houve correção de rodas. O caso também testa essa abstenção:
um objeto novo não deve receber alterações específicas de personagens/carros.

`tests/reference_cases/chest.json` registra identidade da imagem decodificada,
dimensão, ordem das vistas e contratos de abstenção/fechamento/orçamento.
A identidade decodificada evita confundir regravação do PNG com outra imagem.
Fechadura, dobradiças, alças e cintas ainda precisam de inspeção visual.

## Evolução e limites

O candidato `d99ec210-92f4-441c-aef6-dff2a487ee67` reaproveitou o volume
neural do controle, adicionando proteção de peças finas e mapas de normais.
Não representa uma nova inferência neural. Os três LODs ficaram fechados,
com 8.000 / 4.000 / 2.000 faces, e importaram no Godot com tangentes e mapas.

| Silhueta contra as referências | Controle | Candidato |
| --- | ---: | ---: |
| Quatro vistas usadas no condicionamento | 92,01% | 92,09% |
| Quatro oblíquas fora do condicionamento direto | 92,28% | 92,51% |

Câmeras ajustadas independentemente para cada vista; são imagens da mesma
prancha, sem câmeras reais conhecidas. Esses valores não são uma nota de
fidelidade geral. O ganho é pequeno; detalhes de pintura e o encaixe entre
vistas ainda apresentam defeitos visíveis.

A silhueta de um objeto quase simétrico pode aceitar uma câmera inadequada.
O diagnóstico encontrou ajustes oblíquos com elevação negativa. Testamos
orientação oposta e custo com cor: alguns candidatos melhoraram cor, mas
perderam mais de três pontos de IoU. Nenhum passou o critério conservador;
nenhuma imagem foi relabelada nem câmera de produção alterada. Não há
evidência suficiente para atribuir o problema aos rótulos enviados.

O baú também expôs um defeito da interface: a recentralização cortava objetos
largos em painéis estreitos. O enquadramento agora considera os oito cantos
da caixa e a proporção do painel. A captura real foi conferida no navegador;
os testes cobrem objetos largos e altos em quatro proporções de viewport.

## Reprodução local

```powershell
./.venv/Scripts/python.exe scripts/audit_reference_case.py data/models/ID --output data/experiments/auditoria-nova --case tests/reference_cases/chest.json
./.venv/Scripts/python.exe scripts/diagnose_view_orientation.py data/models/ID --output data/experiments/orientacao-nova
```

Consulte `--help` para opções. A prancha e os resultados binários não são
distribuídos. Registros numéricos: [auditoria](experimentos/bau-auditoria-2026-12-10.json),
[orientação](experimentos/bau-orientacao-2026-12-10.json) e
[comparação dos redutores](ACESSORIOS-FINOS.md).

Próximo ciclo: restringir câmeras com evidências locais e consistência entre
vistas antes de reprojetar a pintura. Separação de tampa, pivôs e animação
continuam posteriores à qualidade estática.
