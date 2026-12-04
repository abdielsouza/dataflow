
import "./HomePage.css";
import { useCurrentUser } from "../features/users/userQueries";
import { LoginForm } from "../features/auth/LoginForm";
import { useNavigate } from "react-router-dom";

export default function HomePage() {
  const { data: user, isLoading } = useCurrentUser();
  const navigate = useNavigate();

  if (isLoading) {
    return <div>Carregando...</div>;
  }

  return (
    <div className="homepage-container">
      <h1>Bem-vindo ao Dataflow</h1>
      <p>Plataforma de análises de dados moderna e colaborativa.</p>
      {user ? (
        <button onClick={() => navigate("/dashboard")}>Ir para o Dashboard</button>
      ) : (
        <LoginForm onSuccess={() => navigate("/dashboard")} />
      )}
    </div>
  );
}
