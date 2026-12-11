# Resumen EDA (EPA)

## Volúmenes
- Interim: 2.627.372 filas × 97 columnas
- Fase 1 (16–64): 1.626.199 filas × 26 columnas
- Fase 2 (ocupados): 1.079.939 filas × 32 columnas

## Targets
- Fase 1: Ocupado 65,17 % · Parado 8,76 % · Inactivo 26,07 %
- Fase 2: subempleo (AOI=03) 7,59 %

## Periodo
2021T1 a 2026T1 (todos los trimestres).

## Figuras
`01` volúmenes, `02` cobertura temporal, `03` target Fase 1, `04` edad/sexo, `05` educación, `06` subempleo, `07` horas, `08` jornada, `09` nulos estructurales, `10` evolución estado, `11` evolución subempleo, `12` CCAA con más paro.

## Notas
Los nulos altos en origen, formación o tipo de contrato no son agujeros: en la EPA muchas preguntas no aplican (p. ej. contrato si no eres asalariado).

Fase 1 sin 65+: si no, el modelo se dedica a pillar jubilados.

Fase 2 solo ocupados. En las figuras de horas y jornada el subempleo se ve bastante claro.

En las leyendas, verde/naranja van a estados laborales y azul/ámbar a las fases del dataset, para no mezclarlos.
