import { LegalPage } from "@/components/legal";

export const metadata = { title: "Términos y condiciones" };

export default function Terms() {
  return (
    <LegalPage title="Términos y condiciones">
      <p>Versión 2026-12. Estos términos regulan el uso de la plataforma Vence360 por parte de las organizaciones registradas y sus usuarios.</p>
      <h2>1. Servicio</h2>
      <p>Vence360 permite registrar obligaciones con fecha de vencimiento y recibir alertas. La plataforma es una herramienta de apoyo: la organización sigue siendo responsable de cumplir sus obligaciones y de verificar las fechas que registra.</p>
      <h2>2. Cuentas</h2>
      <p>El administrador de cada organización es responsable de los usuarios que invita y de los permisos que asigna. Las credenciales son personales e intransferibles.</p>
      <h2>3. Planes y pagos</h2>
      <p>Los planes, precios y límites vigentes se publican en el sitio. El plan Free no requiere medio de pago.</p>
      <h2>4. Datos</h2>
      <p>La organización conserva la titularidad de la información que registra. El tratamiento de datos personales se rige por la Política de privacidad.</p>
      <h2>5. Limitación de responsabilidad</h2>
      <p>Las alertas dependen de la información registrada y de servicios de terceros, como el correo electrónico. Vence360 no garantiza la entrega en todos los casos.</p>
    </LegalPage>
  );
}
