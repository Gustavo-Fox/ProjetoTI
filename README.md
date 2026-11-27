# Chamados de TI

Sistema local para o técnico de informática de uma prefeitura: chamados, visitas técnicas, inventário de equipamentos, descarte com relatório em PDF e relatório gerencial.

## Como iniciar

**Windows (jeito rápido):** dê dois cliques em `iniciar_chamados.bat`.
Na primeira vez ele instala as dependências (precisa de internet) e abre o sistema em `http://127.0.0.1:5000`. Deixe a janela preta aberta enquanto estiver usando.

**Manualmente (qualquer sistema):**

```
pip install -r requirements.txt
python run.py
```

Requisitos: Python 3.8 ou superior (instalado com "Add Python to PATH"). Dependências: Flask, Pillow (miniaturas) e reportlab (PDF).

## Estrutura do projeto

```
chamados_ti/
├── run.py                    ponto de entrada
├── requirements.txt
├── iniciar_chamados.bat      atalho para Windows
├── dados/                    CRIADA AUTOMATICAMENTE: banco, anexos e chave da sessão
└── app/
    ├── __init__.py           fábrica da aplicação (create_app), filtros e erros
    ├── config.py             constantes: status, prazos, limites de anexos, nome do órgão
    ├── db.py                 conexão SQLite, esquema, migrações, códigos sequenciais
    ├── security.py           proteção CSRF e cabeçalhos de segurança
    ├── repos/                camada de acesso ao banco (todo o SQL fica aqui)
    │   ├── chamados.py  anexos.py  equipamentos.py  descartes.py  cadastros.py  relatorios.py
    ├── services/             regras que não são SQL nem rota
    │   ├── arquivos.py       validação, gravação, miniaturas, substituição de anexos
    │   ├── pdf.py            relatório de descarte em PDF
    │   └── backup.py         zip de backup
    ├── blueprints/           rotas separadas por assunto
    │   ├── chamados.py  anexos.py  equipamentos.py  descartes.py  cadastros.py  relatorios.py
    ├── templates/            HTML (Jinja), uma pasta por assunto
    └── static/               css/style.css e js/app.js
```

Regra de trabalho em equipe: **rota** só trata a requisição e chama **repos/services**; **SQL** só em `repos/`; **HTML** só em `templates/`; **estilo** só em `static/`. Assim duas pessoas raramente editam o mesmo arquivo.

## Como usar

1. **Novo chamado:** categoria, prioridade, solicitante, contato, setor/unidade e descrição. Equipamento e anexos são opcionais. O prazo vem da prioridade, mas pode ser alterado.
2. **Atualizar chamado:** registre o que foi feito, tempo gasto, status, prioridade e anexos.
3. **Visitas técnicas:** agende no chamado (data e hora). Aparecem em **Agenda** e no contador da tela inicial.
4. **Cancelar chamado (sem apagar):** no fim da tela do chamado, "Cancelar este chamado" exige uma justificativa (mínimo 10 caracteres). O chamado fica com status *Cancelado*, a justificativa entra no histórico, as visitas pendentes são canceladas e ele deixa de contar como "em aberto". Para ver cancelados, use o filtro de status. Dá para **reabrir** (também com justificativa).
5. **Equipamentos:** inventário com patrimônio, modelo, série e local; cada item mostra seu histórico de chamados.
6. **Descarte:** veja a seção abaixo.
7. **Relatório:** por período, com abertos, resolvidos, cancelados, tempo médio, horas de atendimento e rankings. Exporta CSV (Excel).

### Anexos

- **Tipos aceitos:** jpg, jpeg, png, gif, webp, pdf, doc, docx, xls, xlsx, odt, ods, txt, log, csv e zip. Outros (como .exe) são recusados.
- **Limites por arquivo:** imagens 10 MB · PDF e Office 20 MB · txt/log/csv 5 MB · zip 30 MB. Máximo de 10 arquivos por envio e 120 MB por requisição.
- O conteúdo é conferido (uma imagem corrompida ou um "PDF" que não é PDF é recusado).
- **Miniaturas** automáticas para imagens.
- Em cada anexo, **Opções → Substituir** troca o arquivo e **Remover** apaga (ambos ficam registrados no histórico do chamado).
- Também é possível adicionar anexos depois, sem criar uma atualização.

Os limites ficam em `app/config.py` (`TIPOS_ARQUIVO`, `MAX_ARQUIVOS_POR_ENVIO`, `MAX_ENVIO_TOTAL`).

### Descarte de equipamentos

1. Em **Descarte → Novo lote de descarte**, informe responsável, destino (reciclagem, empresa licenciada, doação, leilão...), destinatário e, se houver, o nº do processo.
2. Selecione os equipamentos do inventário (com filtro) e defina motivo e condição. Itens que não estão no inventário podem ser adicionados manualmente.
3. Enquanto o lote está **Em preparo**, os equipamentos ficam como *Aguardando descarte*. Dá para ajustar motivo e condição de cada item, remover itens ou cancelar o lote (com justificativa), e os equipamentos voltam à situação anterior.
4. **Gerar relatório em PDF** a qualquer momento: cabeçalho do órgão, data de emissão, dados do lote, tabela dos equipamentos, resumo por tipo, observações e campos de assinatura. Em preparo, o PDF sai marcado como rascunho.
5. **Concluir descarte:** os equipamentos do inventário passam para *Baixado*, o lote fica travado e o PDF final está pronto para assinatura.

Os dados de cada item são gravados no lote no momento da inclusão, então o PDF não muda se o cadastro do equipamento for editado depois.

## Personalização

Em `app/config.py`: `ORGAO` e `SETOR` (nome no sistema e nos PDFs), `PRAZOS`, `STATUS`, `TIPOS`, `EQ_TIPOS`, `DESC_DESTINOS`, `DESC_MOTIVOS`, `DESC_CONDICOES` e os limites de anexos. Locais e categorias se editam no próprio sistema.

## Backup e dados

Tudo fica na pasta `dados/` (banco `chamados.db`, anexos em `uploads/` e a chave da sessão `secret.key`).

- Pelo sistema: link **Baixar backup completo** no rodapé (zip com banco e anexos).
- Manualmente: copie a pasta `dados/`.
- Para restaurar: feche o sistema e coloque a pasta `dados/` (ou o `chamados.db` e `uploads/` do zip) de volta.
- Para guardar os dados em outro lugar, defina a variável de ambiente `CHAMADOS_DADOS` com o caminho da pasta.

### Atualizando da versão anterior (arquivo único)

Se você já usava o `app_chamados.py`, coloque o `chamados.db` e a pasta `uploads/` na raiz desta pasta (ao lado do `run.py`). Na primeira execução eles são movidos para `dados/` e o banco é atualizado automaticamente, sem perder chamados ou anexos. Anexos antigos ganham miniatura na primeira vez que são exibidos.

## Segurança

O sistema roda só neste computador (`127.0.0.1`) e **não tem login**. Os formulários têm proteção CSRF e os anexos são validados, mas não exponha o sistema na rede da prefeitura sem antes adicionar autenticação. Não registre senhas nos campos de texto.

## Problemas comuns

- **"Python não encontrado":** instale o Python e marque "Add Python to PATH".
- **Porta 5000 em uso:** altere `port=5000` no final do `run.py` e use o novo endereço.
- **Erro ao instalar:** verifique a internet e rode `pip install -r requirements.txt` manualmente.
- **"Sessão expirada ou formulário inválido":** recarregue a página e envie de novo (acontece se o sistema foi reiniciado com a aba antiga aberta).
