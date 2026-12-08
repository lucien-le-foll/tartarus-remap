.pragma library

var ivory = "#F6F2E4"
var sage = "#CCD0BE"
var lime = "#C6F24E"
var onLime = "#1B2A12"
var key = Qt.rgba(240 / 255, 240 / 255, 220 / 255, 0.11)
var line = Qt.rgba(236 / 255, 240 / 255, 208 / 255, 0.2)
var water = Qt.rgba(7 / 255, 11 / 255, 9 / 255, 0.46)

// Une couleur par layer, et l'encre lisible dessus.
var tint = ["", "#F6F2E4", "#D1C9FF", "#FFB183"]
var deep = ["", "#20241A", "#2E2347", "#4A1F08"]

// Nénuphar, feuille, fleur.
var shape = ["",
    "M8 8L11.6 1.9A7 7 0 1 1 8.6 1Z",
    "M14 2C14.6 8.6 12.4 14 7 14C3.6 14 2 11.8 2 9C2 4.4 7.4 2.4 14 2Z",
    "M8 8C4.6 6.4 5.2 1 8 1C10.8 1 11.4 6.4 8 8C9.6 4.6 15 5.2 15 8C15 10.8 9.6 11.4 8 8C11.4 9.6 10.8 15 8 15C5.2 15 4.6 9.6 8 8C6.4 11.4 1 10.8 1 8C1 5.2 6.4 4.6 8 8Z"]

// Des galets : quatre coins un peu différents d'une touche à l'autre.
function corner(index, k) {
    return 25 + (index * 7 + k * 5 + index * k) % 10
}
