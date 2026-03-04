import { useNavigate } from "react-router-dom";
import { ChevronLeft } from "lucide-react";

interface BackButtonProps {
  label?: string;
  className?: string;
}

/**
 * Reusable BackButton Component
 * 
 * Navigates to the previous page using browser navigation history.
 * Provides consistent styling with the application's design system.
 * 
 * @param label - Button label (default: "Back")
 * @param className - Optional custom CSS classes
 * 
 * @example
 * <BackButton />
 * <BackButton label="Go Back" />
 * <BackButton label="Previous" className="custom-class" />
 */
const BackButton = ({ label = "Back", className = "" }: BackButtonProps) => {
  const navigate = useNavigate();

  const handleBack = () => {
    if (window.history.length > 1) {
      navigate(-1);
    } else {
      navigate("/");
    }
  };

  return (
    <button
      onClick={handleBack}
      className={`inline-flex items-center gap-2 btn-secondary ${className}`}
      aria-label={label}
    >
      <ChevronLeft size={16} />
      {label}
    </button>
  );
};

export default BackButton;
