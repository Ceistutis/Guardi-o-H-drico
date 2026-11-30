# Documentação técnica

| Documento | Conteúdo |
| --- | --- |
| [Guardiao_Hidrico_Documentacao_Tecnica.pdf](Guardiao_Hidrico_Documentacao_Tecnica.pdf) | Documento completo: arquitetura, hardware, firmware, comunicação, painéis, ferramentas, testes e auditoria |
| [api_esp32.md](api_esp32.md) | Contrato da API HTTP do ESP32 (rotas, campos e regras) |
| [roteiro_apresentacao.md](roteiro_apresentacao.md) | Roteiro para demonstrar o sistema |
| [validacao.md](validacao.md) | O que foi testado, como, e o que depende da bancada física |
| [img/](img/) | Capturas de tela das três interfaces |

O PDF é gerado por [pdf/gerar_documentacao.py](pdf/gerar_documentacao.py):

```powershell
.\.venv\Scripts\python.exe -m pip install -r docs/pdf/requirements.txt
.\.venv\Scripts\python.exe docs/pdf/gerar_documentacao.py
```

A wiki no Notion concentra decisões, compras, fotos e resultados de ensaios; o ClickUp concentra tarefas e sprints.
Ao registrar a evidência de um teste, cite a versão do firmware e o commit do código.
