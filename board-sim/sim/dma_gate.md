# Timer DMA gate

Status: **not passed.** No DShot frame has been produced, and no flight was run from this folder.

Renode commit `868b1ac` models `STM32_Timer` compare output on PC6–PC9, and it does not request DMA. In that tree, `UDE` and `CC1DE`–`CC4DE` are register tags, and `DCR`/`DMAR` have no registers behind them. Betaflight's DShot, including the bitbang path, needs those DMA requests. `QUADFC_H743` therefore sets `DEFAULT_DSHOT_BITBANG` off so the image uses timer compare DMA, and this folder does not claim those pins toggle.

The pass condition, unchanged from the firmware plan: one known DShot buffer transferred to PC6–PC9, checked bit by bit, with the bit period within ±5% of 3.33 µs. Until that trace exists, do not attach an ESC model and do not call a run a flight.

DMAMUX request numbers used for the SPI overlay are from the STM32H7 header in the Betaflight tree: SPI1_RX 37, SPI1_TX 38, SPI2_RX 39, SPI2_TX 40. Only the receive requests are wired, matching the existing SPI4 line in `stm32h7.repl`. Transmit DMA is still the partial model described in the stage 1 coverage note.
