"""Errores de dominio compartidos. Los adaptadores HTTP los traducen a códigos de estado."""


class ErrorDeDominio(Exception):
    """Base de los errores que expresan una regla de negocio."""


class NoEncontrado(ErrorDeDominio):
    pass


class Conflicto(ErrorDeDominio):
    pass


class ReglaDeNegocioViolada(ErrorDeDominio):
    pass


class AccesoDenegado(ErrorDeDominio):
    pass
