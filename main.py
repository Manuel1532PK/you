from datetime import datetime
from typing import Optional, List

from fastapi import FastAPI, HTTPException, Depends
from sqlmodel import SQLModel, Field, Session, create_engine, select
from enum import Enum
from pydantic import validator


#Crar modelos agendamiento de cita

class GeneroEnum(str, Enum): # crear enumeración para el género, que solo pueda tomar ciertos valores predefinidos.
    sin_registrar = "Sin registrar"
    F = "F"
    M = "M"

class TipoDocumentoEnum(str, Enum): # crear enumeración para el tipo de documento, que solo pueda tomar ciertos valores predefinidos.
    sin_registrar = "Sin registrar"
    CC = "CC"
    TI = "TI"
    PAS = "PAS"
    

class Cliente(SQLModel, table=True): #se define un modelo de datos para la tabla "Cliente" en la base de datos. Hereda de SQLModel y se indica que es una tabla con table=True.
    idCliente: Optional[int] = Field(default=None, primary_key=True)
    nombre: str = Field(index=True)

    @validator("nombre") #valinda que el nombre no este vacio ni que contenga solo espacios en blanco. Si el nombre es inválido, se lanza una excepción ValueError.
    def nombre_no_vacio(cls, v):
        if not v.strip():
            raise ValueError("El nombre no puede estar vacío")
        return v

    tipo_documento: TipoDocumentoEnum = Field(default=TipoDocumentoEnum.sin_registrar)
    numero_documento: int = Field(index=True)
      
    genero: GeneroEnum = Field(default=GeneroEnum.sin_registrar)
    telefono: int = Field(index=True)

    @validator("telefono") # valida que el numero de telefono sea positivo y tenga exactamente 10 digitos. Si el teléfono es inválido, se lanza una excepción ValueError.
    def validar_telefono(cls, v):  
        if v <= 0:
            raise ValueError("El teléfono debe ser un número positivo")
        if len(str(v)) != 10: #cuenta cuantos ccaracteres tiene el número de teléfono. Si no tiene 10 dígitos, se lanza una excepción ValueError.
            raise ValueError("El teléfono debe tener exactamente 10 dígitos")
        return v
    
class AgregarCliente(SQLModel): #se define un modelo de datos para agregar un nuevo cliente. No tiene primary_key porque se espera que la base de datos genere automáticamente el idCliente.
    nombre: str
    tipo_documento: TipoDocumentoEnum = Field(default=TipoDocumentoEnum.sin_registrar)
    numero_documento: int
    genero: GeneroEnum = Field(default=GeneroEnum.sin_registrar)
    telefono: int

class EditarCliente(SQLModel): #se define un modelo de datos para editar un cliente existente.

    nombre: Optional[str] = None
    genero: Optional[GeneroEnum]= None
    telefono: Optional[int] = None

#Crear API

app = FastAPI()
DATABASE_URL = "mysql+mysqlconnector://root:@localhost:3306/agendamiento"
engine = create_engine(DATABASE_URL, echo=True)
SQLModel.metadata.create_all(engine)


@app.on_event("startup") #Es un evento especial que se ejecuta automáticamente cuando la aplicación FastAPI arranca.
def on_startup():
    SQLModel.metadata.create_all(engine) #Esto lo que hace es crear todas las tablas en la base de datos según los modelos que definiste (Cliente, Cita, etc.), si aún no existen.

def get_session(): #Es una función generadora que abre una sesión con la base de datos usando el engine.
    with Session(engine) as session:
        yield session # permite que FastAPI inyecte esa sesión en los endpoints cuando la necesites.

#crear rutas (endpoints) para el CRUD de clientes

@app.post("/clientes/", response_model=Cliente) #se define un endpoint POST para crear un nuevo cliente. El payload se valida usando el modelo AgregarCliente y se guarda en la base de datos.
def crear_cliente(payload:AgregarCliente, session: Session = Depends(get_session)):
    cliente =  Cliente(**payload.dict())
    session.add(cliente)
    session.commit()
    session.refresh(cliente)
    return cliente

@app.get("/clientes/", response_model=List[Cliente]) #se define un endpoint GET para listar clientes. Se puede filtrar por nombre usando un parámetro opcional. Se ordena la lista de clientes por nombre ascendente.
def list_cliente(nombre: Optional[str] = None, session: Session = Depends(get_session)):
    cliente = select(Cliente)

    if nombre is not None:
        # ilike hace búsqueda insensible a mayúsculas/minúsculas y acepta comodines
        cliente = cliente.where(Cliente.nombre.ilike(f"%{nombre}%"))

    cliente = cliente.order_by(Cliente.nombre.asc())
    return session.exec(cliente).all()

@app.get("/clientes/{idCliente}", response_model=Cliente) #se define un endpoint GET para mostrar un cliente específico por el idCliente. Si el cliente no existe, se lanza una excepción HTTP 404.
def mostrar_cliente(idCliente: int, session: Session = Depends(get_session)):
    cliente = session.get(Cliente, idCliente)
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return cliente

@app.get("/clientes/documento/{numero_documento}", response_model=Cliente) #se define un endpoint GET para mostrar un cliente específico por el numero_documento. Si el cliente no existe, se lanza una excepción HTTP 404.
def mostrar_cliente_por_documento(numero_documento: int, session: Session = Depends(get_session)):
    cliente = session.exec(select(Cliente).where(Cliente.numero_documento == numero_documento)).first() #el cliente se busca en la base de datos usando el número de documento. Si no se encuentra, se lanza una excepción HTTP 404.
    # session.exec() ejecuta la consulta y .first() devuelve el primer resultado o None si no hay resultados.
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return cliente

@app.patch("/clientes/{idCliente}", response_model=Cliente) #Editar cliente 
def actualizar_cliente(idCliente: int, payload: EditarCliente, session: Session = Depends(get_session)):
    cliente = session.get(Cliente, idCliente)
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")

    updates = payload.model_dump(exclude_unset=True) #Esto obtiene los datos del payload que no son None (es decir, los campos que el usuario realmente quiere actualizar).
    for key, value in updates.items():
        setattr(cliente, key, value) #Esto actualiza el atributo del objeto cliente con el nuevo valor.

    session.add(cliente)
    session.commit()
    session.refresh(cliente)
    return cliente