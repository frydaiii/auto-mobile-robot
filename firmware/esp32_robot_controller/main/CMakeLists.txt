idf_component_register(
    SRCS "main.cpp" "peripherals.cpp" "local_link.cpp"
    INCLUDE_DIRS "." "../core"
    PRIV_REQUIRES driver esp_driver_gpio esp_driver_i2c esp_driver_pcnt esp_driver_uart
                  esp_event esp_netif esp_timer esp_wifi lwip mbedtls nvs_flash
)
target_compile_features(${COMPONENT_LIB} PRIVATE cxx_std_17)
