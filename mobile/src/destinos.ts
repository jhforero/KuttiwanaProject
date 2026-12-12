/**
 * Destinos del inicio de la app.
 *
 * En el MVP la lista vive en la app: solo Cartagena tiene catálogo y los demás son "Próximamente"
 * (tocarlos registra interés para decidir qué destino abrir después). Cuando haya más destinos,
 * esta lista vendrá del API, y las fotos, del almacenamiento de objetos (ADR-0017, ADR-0020).
 *
 * Fotos de Unsplash, libres de uso bajo la Licencia Unsplash. Se conserva el crédito del autor.
 */
export type Destino = {
  id: string;
  nombre: string;
  region: string;
  lema: string;
  foto: string;
  credito: string;
  activo: boolean;
};

const unsplash = (foto: string) => `https://images.unsplash.com/${foto}?w=1080&q=70&auto=format&fit=crop`;

export const DESTINOS: Destino[] = [
  {
    id: 'cartagena',
    nombre: 'Cartagena',
    region: 'Caribe · Bolívar',
    lema: 'Ciudad amurallada, islas y atardeceres',
    foto: unsplash('photo-1584115937617-2606161f3411'),
    credito: 'Marco Almanza / Unsplash',
    activo: true,
  },
  {
    id: 'santa-marta',
    nombre: 'Santa Marta',
    region: 'Caribe · Magdalena',
    lema: 'Sierra Nevada, Tayrona y Taganga',
    foto: unsplash('photo-1708716175154-32344ec0868a'),
    credito: 'Chema Photo / Unsplash',
    activo: false,
  },
  {
    id: 'eje-cafetero',
    nombre: 'Eje Cafetero',
    region: 'Andes · Quindío',
    lema: 'Valle del Cocora y fincas de café',
    foto: unsplash('photo-1672851612881-775cfd248971'),
    credito: 'David Restrepo / Unsplash',
    activo: false,
  },
  {
    id: 'medellin',
    nombre: 'Medellín',
    region: 'Andes · Antioquia',
    lema: 'La ciudad de la eterna primavera',
    foto: unsplash('photo-1504459804600-016ce331e1e2'),
    credito: 'Krissia Cruz / Unsplash',
    activo: false,
  },
  {
    id: 'guatape',
    nombre: 'Guatapé',
    region: 'Andes · Antioquia',
    lema: 'La Piedra del Peñol y su embalse',
    foto: unsplash('photo-1539617546058-a8f9510b464e'),
    credito: 'Robin Noguier / Unsplash',
    activo: false,
  },
  {
    id: 'bogota',
    nombre: 'Bogotá',
    region: 'Andes · Cundinamarca',
    lema: 'La Candelaria, Monserrate y museos',
    foto: unsplash('photo-1759375242319-b0a3ad1398ed'),
    credito: 'Reza Madani / Unsplash',
    activo: false,
  },
  {
    id: 'villa-de-leyva',
    nombre: 'Villa de Leyva',
    region: 'Andes · Boyacá',
    lema: 'Pueblo colonial entre montañas',
    foto: unsplash('photo-1700107415046-abfb2feb7d9c'),
    credito: 'Fernando Montes Vicaria / Unsplash',
    activo: false,
  },
  {
    id: 'la-guajira',
    nombre: 'La Guajira',
    region: 'Caribe · La Guajira',
    lema: 'Desierto, mar y cultura wayuu',
    foto: unsplash('photo-1537912537193-2d605c4396b2'),
    credito: 'Roxanne Desgagnés / Unsplash',
    activo: false,
  },
  {
    id: 'san-andres',
    nombre: 'San Andrés',
    region: 'Caribe insular',
    lema: 'El mar de los siete colores',
    foto: unsplash('photo-1723502436200-6aaaa56cc1d5'),
    credito: 'Diego Céspedes Cabrera / Unsplash',
    activo: false,
  },
];
