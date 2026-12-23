# Repository Coverage

[Full report](https://htmlpreview.github.io/?https://github.com/Uno-Takashi/MiraBox-GitHub-Monitor-Plugin/blob/python-coverage-comment-action-data/htmlcov/index.html)

| Name                                                      |    Stmts |     Miss |   Branch |   BrPart |   Cover |   Missing |
|---------------------------------------------------------- | -------: | -------: | -------: | -------: | ------: | --------: |
| src/github\_monitor/adapters/credentials/stores.py        |       89 |        3 |       14 |        2 |     95% |48, 93, 112 |
| src/github\_monitor/adapters/github/gateway.py            |      171 |        3 |       54 |        6 |     96% |63, 76-\>88, 81-\>79, 143-\>159, 148, 158, 178-\>188 |
| src/github\_monitor/adapters/github/transport.py          |      214 |        9 |       62 |        2 |     96% |121-122, 125-126, 176-177, 207, 214-\>216, 259-260 |
| src/github\_monitor/adapters/render/pictures.py           |      264 |        2 |       46 |        2 |     99% |  178, 180 |
| src/github\_monitor/adapters/simulator/github.py          |      118 |        1 |       30 |        0 |     99% |        79 |
| src/github\_monitor/adapters/streamdock/actions/base.py   |      138 |        1 |       42 |        1 |     99% |        58 |
| src/github\_monitor/adapters/streamdock/inspector.py      |       74 |        3 |       16 |        0 |     97% |     75-77 |
| src/github\_monitor/adapters/streamdock/presenter.py      |      310 |        7 |      128 |        4 |     97% |54-55, 72, 264-\>273, 282, 348, 370-371 |
| src/github\_monitor/adapters/streamdock/runtime/logger.py |       49 |        1 |       12 |        1 |     97% |        21 |
| src/github\_monitor/application/feeds.py                  |      151 |        1 |       14 |        1 |     99% |       131 |
| src/github\_monitor/application/monitor.py                |      203 |        1 |       38 |        2 |     99% |67, 111-\>114, 248-\>exit |
| src/github\_monitor/domain/gate.py                        |       35 |        1 |       10 |        1 |     96% |        64 |
| **TOTAL**                                                 | **2560** |   **33** |  **584** |   **22** | **98%** |           |

37 files skipped due to complete coverage.


## Setup coverage badge

Below are examples of the badges you can use in your main branch `README` file.

### Direct image

[![Coverage badge](https://raw.githubusercontent.com/Uno-Takashi/MiraBox-GitHub-Monitor-Plugin/python-coverage-comment-action-data/badge.svg)](https://htmlpreview.github.io/?https://github.com/Uno-Takashi/MiraBox-GitHub-Monitor-Plugin/blob/python-coverage-comment-action-data/htmlcov/index.html)

This is the one to use if your repository is private or if you don't want to customize anything.

### [Shields.io](https://shields.io) Json Endpoint

[![Coverage badge](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/Uno-Takashi/MiraBox-GitHub-Monitor-Plugin/python-coverage-comment-action-data/endpoint.json)](https://htmlpreview.github.io/?https://github.com/Uno-Takashi/MiraBox-GitHub-Monitor-Plugin/blob/python-coverage-comment-action-data/htmlcov/index.html)

Using this one will allow you to [customize](https://shields.io/endpoint) the look of your badge.
It won't work with private repositories. It won't be refreshed more than once per five minutes.

### [Shields.io](https://shields.io) Dynamic Badge

[![Coverage badge](https://img.shields.io/badge/dynamic/json?color=brightgreen&label=coverage&query=%24.message&url=https%3A%2F%2Fraw.githubusercontent.com%2FUno-Takashi%2FMiraBox-GitHub-Monitor-Plugin%2Fpython-coverage-comment-action-data%2Fendpoint.json)](https://htmlpreview.github.io/?https://github.com/Uno-Takashi/MiraBox-GitHub-Monitor-Plugin/blob/python-coverage-comment-action-data/htmlcov/index.html)

This one will always be the same color. It won't work for private repos. I'm not even sure why we included it.

## What is that?

This branch is part of the
[python-coverage-comment-action](https://github.com/marketplace/actions/python-coverage-comment)
GitHub Action. All the files in this branch are automatically generated and may be
overwritten at any moment.