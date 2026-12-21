# Cenários modulares no Bichinho

## Importar

Rode na raiz do CardLine. Para conferir a entrega aprovada sem ligar a GPU, use o primeiro comando. Para outro lote, pule a exportação e passe a pasta runs/ID/bundle gerada pelo Asset Factory ao segundo comando.

```bash
(cd ../asset-factory && uv run --frozen asset-bundle examples/bosque --recipe scenes/bosque.yaml)
uv run python scripts/import_scene.py ../asset-factory/examples/bosque/bundle --place bosque
uv run -q pytest -q tests/test_scene_bundle.py
node --check cardline/web/petscenery.js
node --check cardline/web/app.js
```

O exportador vive no outro projeto. A receita, o recorte das partes e os parâmetros para regenerar uma única peça estão no guia docs/cenas.md de lá. A entrada para o CardLine é um pacote local de produção, com bundle.json no formato 1 e as imagens PNG que ele lista. O importador valida nomes, limites, hashes e pivôs antes de atualizar cardline/web/petbundles.js e cardline/web/scenes/LUGAR. Revise e versione esses arquivos juntos. O nome de cada atlas WebP sem perdas e do respectivo manifesto inclui um hash do conteúdo. A troca de lote remove apenas a versão anteriormente registrada para o lugar. O servidor não precisa de pesos, ComfyUI, Python da fábrica ou pastas compartilhadas.

## Desenhar

O formato atual serve aos campos em pé de 188 × 300 unidades. Cada unidade corresponde a dois pixels da pintura. Use apenas chaves de lugares existentes em PET_TALL. A Praça tem um desenhista próprio com pontos de intenção e continua reservada. Para outro bioma, reveja o papel dos pontos de interesse e os efeitos específicos antes de cadastrá-lo. O cadastro no registro é automático ao importar.

petscenery.js carrega por demanda. Até o atlas decodificar, ou se faltar um arquivo, o lugar usa o desenho anterior. A conclusão solicita um quadro inclusive com movimento reduzido. O terreno e as sombras ficam em memória. Os quadros de água, os grupos de flores e os gomos se movem pelo relógio de oito quadros por segundo. O pivô prende a base de cada parte. A posição da instância menos a âncora define a origem da peça. A profundidade é o y dos pés. Os recortes da máscara usam a grade lógica.

O passeio consulta o mapa de piso e as elipses dos obstáculos. As ações que pousam na pedra, os pares, a chegada, o voo e a luta continuam usando seus destinos. A defesa mantém todas as rotas, inclusive quando um monstro atravessa a margem. A máscara da copa protege a leitura dos personagens. O arbusto reage ao sucesso de forragear, sem dar um item novo. Os contatos virtuais mantêm o poço disponível para beber.

## Conferência

Verifique o conjunto sobre fundos claros e escuros. Compare uma peça parada com a união de seus gomos. Observe o pé de uma árvore durante o vento, o rio durante o loop, a sombra sob a pedra, o acesso à fruta e o cruzamento atrás da copa. No navegador de QA, siga docs/qa.md. Teste as seis combinações de tema e largura, movimento reduzido, mudança de lugar durante o carregamento, falha de atlas, clima, levas ativas e intervalo. Confira o console e a largura da página. Ao trocar o formato, atualize a skill receber-cena, os testes dos dois lados e a documentação da fábrica antes da importação.

Com o bichinho de teste do dono no lugar e o servidor de QA no ar, rode `uv run --with playwright python scripts/qa_scene.py PASTA_DO_QA --place bosque`. O script confere que os quadros com vento mudam, que os estáticos coincidem e que existe percurso, além de gravar seis capturas em scenes/bosque dentro do QA. Para outra porta defina CARDLINE_QA_PORT.

## Reproduzir a Praia

```bash
(cd ../asset-factory && uv run --frozen asset-bundle examples/praia --recipe scenes/praia.yaml)
uv run python scripts/import_scene.py ../asset-factory/examples/praia/bundle --place praia
uv run --with playwright python scripts/qa_scene.py PASTA_DO_QA --place praia
```

O cenário vem de scenes/praia.yaml com seed 813. O barco, a concha e a estrela servem à exploração, a palmeira ao cochilo e a pedra à escalada. Os dois contatos pond indicam a chegada no raso. O bichinho atravessa a última faixa de espuma só no banho. O desenho de reserva conserva a espuma antiga. Não aplique essa segunda faixa sobre a maré do pacote.
