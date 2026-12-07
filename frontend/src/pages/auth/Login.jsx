import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Eye, EyeOff } from "lucide-react";
import { login } from "../../services/authService";
import { useAuth } from "../../contexts/useAuth";
import "./Login.css";

export default function Login() {
  const navigate = useNavigate();
  const { connexion } = useAuth();

  const [form, setForm] = useState({
    username: "",
    password: "",
  });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [visible, setVisible] = useState(false);

  const handleChange = (e) => {
    setForm({
      ...form,
      [e.target.name]: e.target.value,
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    setError("");
    setLoading(true);

    try {
      const data = await login(form.username, form.password);

      connexion(data);

      navigate("/");
    } catch (err) {
      // Sans réponse du serveur, la saisie n'y est pour rien : on le dit
      setError(err.response
        ? "Identifiant ou mot de passe incorrect. Vérifiez votre saisie, puis réessayez."
        : "Le serveur ne répond pas. Vérifiez votre connexion internet, puis réessayez.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="login-page">

      <div className="login-colonne">
        <div className="logo">
          <div className="logo-circle" aria-hidden="true">IL</div>
          <div>
            <h2>Impact'Lab GDC</h2>
            <p>IMPACT'LAB 360</p>
          </div>
        </div>

      <main className="login-card">
        <h1>Bon retour parmi nous</h1>
        <p className="login-intro">
          Connectez-vous pour retrouver vos programmes et les personnes que vous accompagnez.
        </p>

        <form onSubmit={handleSubmit}>

          <div className="form-group">

            <label htmlFor="username">Votre identifiant</label>

            <input
              id="username"
              type="text"
              name="username"
              autoComplete="username"
              autoFocus
              value={form.username}
              onChange={handleChange}
              required
            />

          </div>

          <div className="form-group">

            <label htmlFor="password">Votre mot de passe</label>

            <div className="login-secret">
              <input
                id="password"
                type={visible ? "text" : "password"}
                name="password"
                autoComplete="current-password"
                value={form.password}
                onChange={handleChange}
                required
              />
              <button
                type="button"
                className="login-oeil"
                onClick={() => setVisible(!visible)}
                aria-label={visible ? "Masquer le mot de passe" : "Afficher le mot de passe"}
                aria-pressed={visible}
              >
                {visible ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}
              </button>
            </div>

          </div>

          {error && (
            <div className="error" role="alert">
              {error}
            </div>
          )}

          <button
            type="submit"
            className="login-valider"
            disabled={loading}
          >
            {loading ? "Connexion en cours…" : "Se connecter"}
          </button>

        </form>

        <p className="login-aide">
          Un souci pour vous connecter ? Parlez-en à la personne qui gère vos accès.
        </p>
        <p className="login-aide">
          <Link to="/signaler">Signaler un manquement en toute confidentialité</Link>, sans compte.
        </p>

      </main>
      </div>

      {/* Panneau de marque, sur grand écran seulement : un aplat aux couleurs de la charte, aucune image à télécharger */}
      <aside className="login-visuel" aria-hidden="true">
        <span className="login-filet" />
        <p className="login-phrase">Suivre chaque programme, chaque personne accompagnée et chaque franc engagé, au même endroit.</p>
        <p className="login-signature">Impact'Lab · IMPACT'LAB 360</p>
      </aside>
    </div>
  );
}
